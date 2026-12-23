# 문제 1 상품 목록 — 원인 분석

코드는 고치지 않았다. 「지금 코드」의 내용은 직접 읽은 것이고, 「고친 뒤」의 숫자는 계산이며 실행해 확인하지 않았다.

## 1. 요청이 지나가는 길

| 순서 | 위치 | 하는 일 |
|---|---|---|
| 주소 | `catalog/urls.py:9` | `/products/` → `views.product_list` |
| 뷰 | `catalog/views.py:27-40` | 상품 queryset을 만든다. 관계 데이터를 미리 읽는 설정(`select_related` · `prefetch_related`)이 없다 |
| 템플릿 | `templates/catalog/product_list.html:17-31` | 상품마다 반복하면서 관계 데이터를 읽는다 |
| 모델 | `catalog/models.py:51-72` | 속성 3개가 부를 때마다 DB를 조회한다 |

## 2. 원인

상품 한 줄을 그릴 때마다 쿼리가 5번 나간다(N+1 쿼리).

| 템플릿 줄 | 읽는 값 | 조회 코드 | 상품당 쿼리 |
|---|---|---|---|
| `product_list.html:20` | `product.category.name` | `views.py:29` (`select_related` 없음) | 1 |
| `product_list.html:23` | `product.ingredient_names` | `models.py:54` | 1 |
| `product_list.html:24` | `product.stock_total` (`with`로 1번) | `models.py:62` | 1 |
| `product_list.html:27` | `product.rating_summary` (class 판단 + 표시 = 2번) | `models.py:68` | 2 |
| 합계 | | | **5** |

고정 쿼리:

- 상품 목록 1번 (`views.py:29`)
- 종류 필터 1번 (`views.py:11`, `category_nav`)
- 종류를 골랐을 때 그 종류 조회 1번 (`views.py:33`)

`member_price` 필터(`templatetags/member.py:14`), context processor(`context_processors.py:6`), 서명 쿠키 세션은 쿼리를 내지 않는다.

### 계산과 측정 대조

| 화면 | 상품 수 | 식 | 계산 | 측정 |
|---|---|---|---|---|
| 케이크 | 20 | 5×20+3 | 103 | 103 |
| 식빵·하드빵 | 120 | 5×120+3 | 603 | 603 |
| 전체 | 600 | 5×600+2 | 3,002 | 3,002 |

세 화면 모두 일치한다. 시간이 늘어나는 주된 이유가 이 쿼리라는 것은 **추측**이다(쿼리 시간과 템플릿 렌더 시간을 나눠 재지 않았다).

## 3. 고치는 방법 비교

| | A. 미리 읽고, 모델 속성이 그것을 쓴다 (추천) | B. DB에서 집계해 온다 |
|---|---|---|
| 방법 | `select_related("category")` + 재료 · 영업 매장 재고 · 보이는 리뷰를 `Prefetch(to_attr=…)`로 미리 읽는다. 속성은 미리 읽은 값이 있으면 쓰고, 없으면 지금처럼 조회한다 | 재고 합 · 별점 합과 수를 `Subquery`로 `annotate`하고 재료만 prefetch한다. 템플릿이 새 이름을 읽는다 |
| 바꾸는 파일 | 2개: `catalog/views.py` · `catalog/models.py` | 2~3개: `views.py` · `product_list.html`, 표시 형식을 함께 쓰려면 `models.py` |
| 쿼리 수(계산) | 전체 5, 종류 선택 6 | 전체 3, 종류 선택 4 |
| 화면 값 | 반올림 · 「외 N개」 · 「품절」 코드를 그대로 쓴다 | 같은 규칙을 새 이름에 다시 연결해야 한다. 재고와 리뷰를 한 JOIN으로 더하면 값이 부풀려진다 |
| 단점 | 재고 · 리뷰 행을 파이썬으로 가져온다(리뷰가 많아지면 메모리 · 시간 증가) | 코드가 더 복잡하고 목록과 상세의 계산 길이 갈라진다 |

**추천: A.** 템플릿을 건드리지 않고 계산 코드가 한 곳에 남는다. 쿼리 수 5~6은 G1 조건(8개 이하, 증가 0) 안이다.

파일 1개(`views.py`)만 바꾸는 방법도 있다. 뷰에서 행 데이터를 직접 만들면 된다. 그러나 R3~R5 규칙이 뷰와 모델에 두 벌 생겨 목록과 상세의 별점이 달라질 수 있어 제외했다. 모델 속성이 `.filter()` · `.order_by()`를 부르는 동안에는 뷰에서 `prefetch_related`만 더해도 효과가 없다.

### A를 구현할 때 지킬 점

- 영업 매장 · 숨김 리뷰 조건은 `models.py` 한 곳에 둔다. 뷰에 다시 쓰면 뮤테이션 `closed-store-stock`(`models.py`만 바꾼다)이 목록을 겨냥하지 못한다.
- `to_attr`를 쓴다. 관계 이름 그대로 prefetch하면 `product.stocks.all()`이 걸러진 일부만 돌려주고, 뮤테이션 `extra-query-per-row`(`product.reviews.count`)가 쿼리를 내지 않아 잡히지 않는다.
- 뮤테이션이 찾는 글자(`ROUND_HALF_UP`, `if len(names) <= 3:`, `store__is_open=True`)를 유지한다.
- 미리 읽은 값은 요청 안의 객체에만 있다. 저장해 두지 않으므로 R7 · 제약 2를 지킨다.

### 남는 한계

페이지를 나눌 수 없으므로(제약 1) 상품이 늘면 화면을 그리는 시간은 여전히 늘어난다. 상품 수와 무관하게 만들 수 있는 것은 쿼리 수다. 요청서의 「시간이 함께 늘지 않는다」는 문자 그대로는 달성하기 어렵다.

## 4. 범위

- 수정 파일: `catalog/views.py`, `catalog/models.py`
- 건드리지 않을 파일: `templates/`, `catalog/shop_views.py`, `catalog/templatetags/`, `catalog/context_processors.py`, `catalog/urls.py`, `reservations/`, `bakery/`, `catalog/seeding.py`
- 마이그레이션은 필요 없다(DB 구조를 바꾸지 않는다).

### 함께 영향받는 화면

| 화면 | 이유 | 근거 |
|---|---|---|
| 상품 상세 `/products/<slug>/` | 리뷰 제목의 별점이 `rating_summary`를 쓴다 | `product_detail.html:21` |

- `ingredient_names` · `stock_total`을 쓰는 곳은 목록뿐이다. 상세의 재료 · 재고는 따로 조회한다(`shop_views.py:24-25`).
- 홈은 `category_nav`를 함께 쓰지만 이 함수는 바꾸지 않는다(`views.py:22`).
- 픽업 예약은 자체 queryset을 쓰고 세 속성을 부르지 않는다(`reservations/views.py:21`).

### 지킬 기능 후보

- 검증 기준에 있는 것: R1~R7
- 표에 없는 새 기능: 상품 상세의 별점, 종류 칸의 종류 이름, 종류 필터 선택(없는 종류는 404), 제목의 상품 개수, 골드 회원의 회원가 칸, 상품이 없을 때의 안내 문구
