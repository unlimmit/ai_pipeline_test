# 문제 3 픽업 예약 — 원인 분석

코드는 고치지 않았다. 「지금 코드」의 내용은 직접 읽은 것이고, 「고친 뒤」의 결과는 계산이며 실행해 확인하지 않았다.

## 1. 요청이 지나가는 길

| 순서 | 위치 | 하는 일 |
|---|---|---|
| 주소 | `bakery/urls.py:5` · `reservations/urls.py:8` | `/reservations/new/` → `views.reservation_new` |
| 입력 해석 | `reservations/views.py:30-44` | 매장 · 상품 · 수량 · 날짜 · 시각을 읽고 `pickup_at`(서울 시각)을 만든다 |
| 규칙 판단 | `reservations/views.py:47-70` | RP5 → RP4 → RP1 → RP2 → RP3 → RP6 순서(제약 1) |
| 저장 | `reservations/views.py:77-83` | 예약 1건 · 알림 1건 |
| 화면 | `templates/reservations/new.html` · `done.html` · `_status.html` | 안내 또는 확인 번호, 「예약 현황」 표 |
| 표 계산 | `reservations/status.py:15-40` | 서울 날짜 · 매장 · 상품별 합계. 받을지는 판단하지 않는다 |
| 모델 | `reservations/models.py:8-37` | 휴무 요일(0=월), 하루 한도, 예약 |

`catalog/context_processors.py:6`(머리글의 등급 · 장바구니 수)과 `bakery/diagnostics.py` 미들웨어는 화면에 끼어들지만 예약 판단에는 쓰이지 않는다.

## 2. 원인

서로 다른 원인 2개다. 한쪽만 고치면 다른 증상은 남는다.

### (가) 휴무 요일 — `reservations/views.py:51`
`int(pickup_date.strftime("%w"))`는 0=일 … 6=토다. 설정 `closed_weekday`는 0=월 … 6=일이다. 그래서 설정한 휴무일의 **전날**을 거절하고 휴무일 당일은 받는다. 안내의 요일 이름(`views.py:52`)은 설정값으로 만들어 「월요일」이라고 나온다.

### (나) 하루 한도 — `reservations/views.py:66`
`filter(..., pickup_at=pickup_at)`는 날짜와 시각이 똑같은 예약만 더한다. 시각이 다르면 `already`가 0이 되어 시각마다 한도가 새로 생긴다(20개에서 끝나지 않고 시각을 바꿀수록 더 받는다 — 계산).

### 계산과 관찰 대조 (지금 2026-12-01(화) 14:00, 본점 휴무 0=월, 한도 12)

| 경우 | 코드대로의 계산 | 계산 결과 | 관찰 · 측정 |
|---|---|---|---|
| 12-07(월) 11:00, 2개 | `%w`=1, 1≠0 | 예약 완료 | 예약 완료 |
| 12-06(일) 11:00, 2개 | `%w`=0, 0=0 | 「월요일 휴무」 거절 | 같음 |
| 11:00 10개 뒤 12:00 3개 | 12:00 합계 0, 0+3≤12 | 예약 완료 | 같음 |
| 11:00 10개 뒤 12:00 2개 | 0+2≤12 | 예약 완료(규칙과 우연히 같음) | 같음 |
| 12-03 10개 뒤 12-02 12:00 10개 | 0+10≤12 | 예약 완료 | 같음 |
| 11:00 10개 뒤 12:00 10개 | 0+10≤12 | 예약 완료, 표에는 20개 「한도 초과」 | 사람이 본 것과 같음 |

표(`status.py:25`)는 날짜로 더하므로 20개가 「한도 초과」로 보인다.

## 3. 고치는 방법 비교

| | A. 뷰의 두 곳만 고친다 (추천) | B. 요일 · 그날 합계 계산을 모델/공용 함수로 옮긴다 |
|---|---|---|
| 방법 | `pickup_date.weekday()`로 비교, `pickup_at__date=pickup_date`로 합산 | 휴무 판단과 그날 합계를 `models.py`에 만들고 뷰 · `status.py`가 함께 쓴다 |
| 바꾸는 파일 | 1개: `reservations/views.py` | 2~3개: `views.py` · `models.py`(· `status.py`) |
| 예상 결과(계산) | 요청의 5경우 모두 규칙과 같음 | 같음 |
| 규칙 · 제약 · 화면 값 | 확인 순서 · 문구 · 숫자 · 저장 · 표 코드 그대로 | 같음. 다만 지금 맞게 나오는 표 계산까지 건드린다 |
| 단점 | 날짜로 묶는 기준이 뷰와 표에 따로 남는다 | 바뀌는 범위와 테스트할 곳이 늘어난다 |

**추천: A.** 원인에 직접 관련된 코드만 바꾼다. 설정의 요일 번호(0=월)를 `%w`에 맞춰 바꾸는 방법은 seed · 제공 테스트 도구 · 모델 표시(`models.py:18`)까지 어긋나 제외했다.

### A를 구현할 때 지킬 점
- `pickup_at__date`는 `TIME_ZONE = "Asia/Seoul"`의 날짜로 비교한다. UTC 날짜로 묶으면 08:00 예약이 전날이 된다(`status.py:19`).
- 뮤테이션이 찾는 글자(`harness/problems/p3_pickup.py:89-125`)를 유지한다: `elif pickup_at < now + ...:`, `pickup_time > last_pickup`, `pickup_date > now.date() + ...`, `quantity > settings.RESERVATION_MAX_QUANTITY`, `if already + quantity > daily_limit:`, `Notification.objects.create(`.

### 남는 한계
- 이미 저장된 휴무일 · 한도 초과 예약은 그대로 남는다(표에 계속 보인다).
- 합계 확인과 저장이 한 트랜잭션으로 묶여 있지 않아, 동시에 들어온 두 요청이 한도를 넘길 수 있다(추측, 재현하지 않았다). 이번 요청 범위 밖이다.

## 4. 범위

| 바꿀 곳 | 정의 | 쓰는 곳 | 파일을 고치나 |
|---|---|---|---|
| `reservation_new` 요일 비교 · 하루 합계 | `views.py:18` | `urls.py:8` 하나 | 고친다 |
| `daily_status` | `status.py:15` | `views.py:26,38,74,84` | 안 고친다(이미 날짜로 더함) |
| `closed_weekday` | `models.py:14` | `views.py:51-52` · `models.py:18` · `seeding.py:34` · `tests/flow.py:42` | 안 고친다(0=월 기준이 맞음) |

- 수정 파일: `reservations/views.py`
- 건드리지 않을 파일: `reservations/models.py`, `reservations/status.py`, `reservations/urls.py`, `reservations/seeding.py`, `reservations/migrations/`, `reservations/tests/flow.py`, `templates/`, `catalog/`, `bakery/`
- 마이그레이션은 필요 없다.

### 함께 영향받는 화면
다른 주소의 화면은 없다. `/reservations/new/`의 거절 안내, 「예약 완료」 화면, 「예약 현황」 표, 그리고 본점 밖 매장의 휴무 요일 판단이 영향을 받는다.

### 지킬 기능 후보
- 검증 기준에 있는 것: OK, RP2~RP6, PRIO
- 표에 없는 새 기능: 다른 매장의 휴무 요일 거절과 안내의 요일 · 매장 이름, 한도는 같은 매장 · 상품 · 서울 날짜만 합산, 한도를 정하지 않은 상품은 20개, 예약 현황 표의 합계와 「한도 초과」 표시
