# 문제 2 회원가 — 원인 분석

코드는 고치지 않았다. 「지금 코드」의 내용은 직접 읽은 것이고, 「고친 뒤」의 값은 계산이며 실행해 확인하지 않았다.

## 1. 요청이 지나가는 길

| 순서 | 위치 | 하는 일 |
|---|---|---|
| 등급 선택 | `catalog/urls.py:11` → `catalog/shop_views.py:31-37` | 세션 `member_tier`에 등급을 둔다 |
| 목록 | `catalog/urls.py:9` → `views.product_list` → `product_list.html:22` | 필터 `member_price`(`catalog/templatetags/member.py:14-18`) |
| 상세 | `catalog/urls.py:10` → `shop_views.py:14-28` → `product_detail.html:9` | 뷰에서 따로 계산 |
| 장바구니 | `catalog/urls.py:12` → `shop_views.py:59-75` → `cart.html:13-20` | 뷰에서 따로 계산 |
| 주문 | `catalog/urls.py:15` → `shop_views.py:78-101` | 뷰에서 따로 계산해 저장 |
| 주문 완료 | `catalog/urls.py:16` → `shop_views.py:104-106` → `order_complete.html:12-19` | 저장한 값을 보여 준다 |
| 배너 | `templates/base.html:57` → `partials/header_extra.html:11` | 글자 「10%」 |
| 표시 형식 | `catalog/templatetags/bakery_format.py:9-12` | 쉼표와 「원」만 붙인다(계산 없음) |
| 설정 | `bakery/settings.py:69` | `{"basic": 0, "gold": 10}` |

## 2. 원인

회원가 규칙이 네 곳에 따로 있고 서로 다르다. 배너는 계산과 무관한 글자다.

| 곳 | 설정 참조 | 끝자리 | 4,350원 · 10% | 4,350원 · 15% |
|---|---|---|---|---|
| 목록 `member.py:16-18` | 함 | 버림 | 3,915 → 3,910 | 3,690 |
| 상세 `shop_views.py:17-19` | 함 | 버림 | 3,910 | 3,690 |
| 장바구니 `shop_views.py:70` | 안 함(`0.9`) | **반올림**(ROUND_HALF_UP, 10원) | 391.5 → **3,920** | 3,920 |
| 주문 `shop_views.py:92` | 안 함(`0.9`) | 버림 | 3,910 | 3,910 |
| 배너 `header_extra.html:11` | 안 함 | — | 「10%」 | 「10%」 |

### 계산과 본 결과 대조

| 값 | 계산 | 본 결과 · 측정 |
|---|---|---|
| 상세 회원가 | 3,910 | 3,910원 |
| 장바구니 단가 / 합계 | 3,920 / 7,840 | 3,920원 / 7,840원 |
| 주문 금액(2개) | 7,820 | 7,820원 |
| 15% 반영 화면 | 2/5 | 2/5 (`harness/results/2/measure-repro.json`) |

10%에서 장바구니만 어긋나는 것은 `정가 × 0.9`의 일의 자리가 5 이상일 때다. 5,000원 → 4,500원, 2,990원 → 2,690원은 같다.

### 15%로 바꿀 때 고칠 곳: 4곳

1. 설정 `bakery/settings.py:69`
2. 장바구니 `catalog/shop_views.py:68-70`
3. 주문 `catalog/shop_views.py:91-92`
4. 배너 `templates/partials/header_extra.html:11`

하드코딩 3곳(2~4), 설정 참조 2곳(`shop_views.py:17`, `member.py:16`). `shop_views.py:69`의 주석에도 「10%」가 있어 함께 지운다. 테스트 `catalog/tests/test_1_features.py`의 R12는 10% 값(3,600원)을 기대하므로 설정을 바꾸면 실패한다(앱 코드가 아니라 위 4곳에 넣지 않았다).

## 3. 고치는 방법 비교

| | A. 계산 모듈을 새로 둔다 (추천) | B. 템플릿 필터 파일에 모은다 |
|---|---|---|
| 방법 | `catalog/pricing.py`에 할인율 읽기와 회원가 계산을 두고 뷰 · 필터가 부른다. 배너는 `member.py`에 더하는 태그로 할인율을 읽는다 | 계산과 할인율 태그를 `templatetags/member.py`에 두고 뷰가 가져다 쓴다 |
| 바꾸는 파일 | 4개: `pricing.py`(새) · `shop_views.py` · `member.py` · `header_extra.html` | 3개: `shop_views.py` · `member.py` · `header_extra.html` |
| 예상 결과(계산) | 10%: 네 화면 3,910원, 합계 7,820원. 15%: 5/5, 설정 참조 1, 하드코딩 0, 바꿀 곳 1 | 같다 |
| 제약 | 제약 1 · 2를 지킨다 | 버림 규칙이 템플릿 코드에 남아 제약 2에 어긋날 수 있다 |
| 단점 | 새 파일 1개 | 뷰가 템플릿 필터에 기댄다 |

**추천: A.** B는 파일이 하나 적지만 제약 2의 「화면 코드(뷰 · 템플릿)」에 템플릿 필터가 들어간다고 볼 수 있고, 의존 방향이 거꾸로다(해석이며 규칙에 명시되지는 않았다). `context_processors.py`로 배너 할인율을 넘기는 방법은 바꾸는 파일이 5개가 되어 택하지 않았다.

### A를 구현할 때 지킬 점

- 일반 등급은 정가를 그대로 돌려준다. 지금 필터의 식을 그대로 쓰면 2,995원이 2,990원이 되어 P1과 정답 데이터셋이 깨진다.
- 정수 계산을 쓴다(`price * (100 - rate) // 100`에서 일의 자리를 버린다). 부동소수점 `0.9`를 쓰지 않는다.
- `settings.MEMBER_DISCOUNT_RATES`를 읽는 줄은 1개만 둔다(G2). 호출할 때마다 읽어 `override_settings`가 먹게 한다.
- 새 코드의 docstring에 `0.9`, `10%`를 적지 않는다. 검사 도구는 `#` 주석만 빼고 센다.
- 금액 형식과 화면 구성(`id="member-banner"`, 「골드 회원 N% 할인」)은 그대로 둔다(제약 4).
- 설정 값은 바꾸지 않는다(제약 3).

### 남는 한계

이미 저장된 주문의 금액은 바뀌지 않는다(주문 완료는 저장한 값을 보여 준다). 다음 달 15% 적용은 운영팀이 설정을 바꿔야 하며, 그때 10% 값을 기대하는 기존 테스트는 따로 손봐야 한다.

## 4. 범위

- 수정 파일: `catalog/pricing.py`(새), `catalog/shop_views.py`, `catalog/templatetags/member.py`, `templates/partials/header_extra.html`
- 건드리지 않을 파일: `bakery/settings.py`, `catalog/context_processors.py`, `catalog/views.py`, `catalog/models.py`, `catalog/urls.py`, `templates/catalog/`, `templates/base.html`, `catalog/seeding.py`, `reservations/`
- 마이그레이션은 필요 없다.

### 왜 이 파일들인가

| 바꿀 것 | 정의 | 쓰는 곳 | 판단 |
|---|---|---|---|
| 상세 회원가 계산 | `shop_views.py:17-19` | `product_detail.html:9` | `shop_views.py` 고침, 템플릿은 그대로 |
| 장바구니 계산 | `shop_views.py:68-72` | `cart.html:13-20` | 같음 |
| 주문 계산 | `shop_views.py:91-94` | `OrderLine` 저장 → `order_complete.html:12-19` | 같음 |
| `member_price` 필터 | `member.py:14` | `product_list.html:2,22` | `member.py` 고침, 목록 템플릿은 그대로 |
| 배너 | `header_extra.html:11` | `base.html:57`(모든 화면) | `header_extra.html` 고침 |

### 함께 영향받는 화면

- `header_extra.html`은 홈 · 목록 · 상세 · 장바구니 · 주문 완료 · 픽업 예약 신청 · 예약 완료가 모두 실행한다.
- 상품 상세의 별점 · 재료 · 재고는 `product_detail`이 함께 만든다(`shop_views.py:24-26`).

### 지킬 기능 후보

- 검증 기준에 있는 것: P1~P4
- 표에 없는 것: 상품 상세 열기 · 별점 · 재료 · 재고, 상품 목록의 회원가 칸, 머리글의 등급 선택 상자
