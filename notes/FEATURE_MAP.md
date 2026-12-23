# 기능 · 코드 · 테스트 매핑

파일을 고치면 「코드」 칸에서 그 파일을 찾아 「테스트」 칸의 테스트를 먼저 돌린다(선별 · 유지 규칙은 `CLAUDE.md` 「공통 규칙」).

- 한 행 = 기능 하나. ID 형식은 `CLAUDE.md` 「고유 ID」를 따른다.
- 「공용」 = 모든 화면이 실행하는 코드다. 바뀌면 테스트를 전부 돌린다.
- 테스트 칸의 여러 항목은 `<br>`로 나눈다. 테스트를 아직 만들지 않은 기능은 비워 둔다.
- 검증 기준 번호는 `harness/CONTRACT-N.md`의 번호다(R · G1은 문제 1, P · N · C1 · G는 문제 2, OK · RP · PRIO · N · C는 문제 3).
- 문제 2를 고치면 새 파일 `catalog/pricing.py`를 그것을 쓰는 행에 더한다.

| 기능 ID | 기능 | 코드(파일:함수) | 테스트(ID → 이름) | 검증 기준 번호 |
|---|---|---|---|---|
| F-CATALOG-001 | 판매 중인 상품만 목록에 보인다 | `catalog/views.py:product_list` | T-CATALOG-001-FUNC-001 → test_r1_only_active_products | R1 |
| F-CATALOG-002 | 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다 | `catalog/views.py:product_list` | T-CATALOG-002-FUNC-001 → test_r2_order_by_category_then_name | R2 |
| F-CATALOG-003 | 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다 | `catalog/models.py:Product.ingredient_names` · `catalog/models.py:Product.list_prefetches` · `templates/catalog/product_list.html` | T-CATALOG-003-FUNC-001 → test_r3_ingredients_sorted_and_shortened | R3 |
| F-CATALOG-004 | 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다 | `catalog/models.py:Product.stock_total` · `catalog/models.py:open_store_stocks` · `catalog/models.py:Product.list_prefetches` · `templates/catalog/product_list.html` | T-CATALOG-004-FUNC-001 → test_r4_stock_counts_open_stores_only | R4 |
| F-CATALOG-005 | 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다 | `catalog/models.py:Product.rating_summary` · `catalog/models.py:visible_reviews` · `catalog/models.py:Product.list_prefetches` · `templates/catalog/product_list.html` | T-CATALOG-005-FUNC-001 → test_r5_rating_without_hidden_reviews | R5 |
| F-CATALOG-006 | 상품명을 누르면 그 상품의 상세 화면으로 간다 | `catalog/views.py:product_list` · `templates/catalog/product_list.html` · `catalog/shop_views.py:product_detail` · `templates/catalog/product_detail.html` | T-CATALOG-006-FUNC-001 → test_r6_name_links_to_detail<br>T-CATALOG-006-FUNC-002 → test_n1_name_link_opens_detail | R6, N1 |
| F-CATALOG-007 | 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다 | `catalog/views.py:product_list` · `catalog/models.py:Product.stock_total` · `catalog/models.py:Product.rating_summary` · `catalog/models.py:Product.list_prefetches` | T-CATALOG-007-FUNC-001 → test_r7_changes_show_on_next_request | R7 |
| F-CATALOG-008 | 상품 상세의 별점도 목록과 같게 보인다 | `catalog/models.py:Product.rating_summary` · `catalog/models.py:visible_reviews` · `catalog/shop_views.py:product_detail` · `templates/catalog/product_detail.html` | T-CATALOG-008-FUNC-001 → test_r8_detail_rating_same_as_list<br>T-CATALOG-008-FUNC-002 → test_n2_detail_rating_same_as_list | R8, N2 |
| F-CATALOG-009 | 목록의 종류 칸에 그 상품의 종류 이름이 보인다 | `catalog/views.py:product_list` · `templates/catalog/product_list.html` | T-CATALOG-009-FUNC-001 → test_r9_category_column | R9 |
| F-CATALOG-010 | 종류를 고르면 그 종류만 보이고, 없는 종류는 찾을 수 없다(404) | `catalog/views.py:product_list` | T-CATALOG-010-FUNC-001 → test_r10_category_filter | R10 |
| F-CATALOG-011 | 제목에 목록의 상품 개수가 보인다 | `catalog/views.py:product_list` · `templates/catalog/product_list.html` | T-CATALOG-011-FUNC-001 → test_r11_row_count_in_heading | R11 |
| F-PRICING-008 | 골드 회원에게는 목록에 회원가 칸이 보이고, 일반 회원에게는 없다 | `catalog/templatetags/member.py:member_price` · `templates/catalog/product_list.html` · `catalog/shop_views.py:set_tier` · `catalog/context_processors.py:member`(공용) · `templates/partials/header_extra.html`(공용) | T-PRICING-008-FUNC-001 → test_r12_gold_member_price_column<br>T-PRICING-008-FUNC-002 → test_n4_member_price_column_only_for_gold | R12, N4 |
| F-CATALOG-012 | 판매 중인 상품이 없으면 안내 문구가 보인다 | `catalog/views.py:product_list` · `templates/catalog/product_list.html` | T-CATALOG-012-FUNC-001 → test_r13_empty_message | R13 |
| F-CATALOG-013 | 목록을 여는 쿼리 수가 상품 수와 무관하다 | `catalog/views.py:product_list` · `catalog/views.py:category_nav` · `catalog/models.py:Product.list_prefetches` · `catalog/models.py:Product.ingredient_names` · `catalog/models.py:Product.stock_total` · `catalog/models.py:Product.rating_summary` · `templates/catalog/product_list.html` | T-CATALOG-013-REG-001 → test_g1_query_count_does_not_grow | G1 |
| F-CATALOG-014 | 상품 상세의 재료와 영업 매장 재고가 보인다 | `catalog/shop_views.py:product_detail` · `templates/catalog/product_detail.html` | T-CATALOG-014-FUNC-001 → test_n3_detail_ingredients_and_open_store_stock | N3 |
| F-PRICING-001 | 일반 등급에는 모든 화면에서 정가가 보인다 | `catalog/shop_views.py:product_detail` · `catalog/shop_views.py:cart_view` · `catalog/shop_views.py:order_create` · `catalog/templatetags/member.py:member_price` · `catalog/context_processors.py:member`(공용) · `templates/partials/header_extra.html`(공용) | T-PRICING-001-FUNC-001 → test_p1_basic_tier_sees_list_price | P1 |
| F-PRICING-002 | 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 | `catalog/shop_views.py:product_detail` · `catalog/shop_views.py:cart_view` · `catalog/shop_views.py:order_create` · `catalog/templatetags/member.py:member_price` | T-PRICING-002-FUNC-001 → test_p2_gold_price_floors_to_10won | P2 |
| F-PRICING-003 | 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 | `catalog/shop_views.py:cart_view` · `catalog/shop_views.py:order_create` · `catalog/shop_views.py:order_complete` · `templates/catalog/cart.html` · `templates/catalog/order_complete.html` | T-PRICING-003-FUNC-001 → test_p3_line_and_total_amounts | P3 |
| F-PRICING-004 | 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 | `templates/partials/header_extra.html`(공용) · `catalog/context_processors.py:member`(공용) | T-PRICING-004-FUNC-001 → test_p4_banner_shows_applied_rate | P4 |
| F-PRICING-005 | 장바구니 단가도 상세 화면의 회원가와 같다 | `catalog/shop_views.py:cart_view` · `catalog/shop_views.py:product_detail` · `catalog/shop_views.py:order_create` | T-PRICING-005-REG-001 → test_c1_cart_price_matches_detail | C1 |
| F-PRICING-006 | 할인율 설정만 바꾸면 다섯 화면이 모두 따라간다 | `catalog/shop_views.py:product_detail` · `catalog/shop_views.py:cart_view` · `catalog/shop_views.py:order_create` · `catalog/templatetags/member.py:member_price` · `templates/partials/header_extra.html`(공용) | T-PRICING-006-REG-001 → test_g1_all_screens_follow_setting | G1 |
| F-PRICING-007 | 할인율은 설정 한 곳에서만 읽고, 화면 코드에 숫자를 적지 않는다 | `catalog/shop_views.py` · `catalog/templatetags/member.py` · `templates/partials/header_extra.html`(공용) | T-PRICING-007-REG-001 → test_g2_single_setting_read_and_no_literals | G2 |
| F-COMMON-001 | 머리글에서 회원 등급을 골라 적용한다 | `catalog/shop_views.py:set_tier` · `templates/partials/header_extra.html`(공용) · `catalog/context_processors.py:member`(공용) | T-COMMON-001-FUNC-001 → test_n5_header_tier_select_applies | N5 |
| F-PICKUP-001 | 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 | `reservations/views.py:reservation_new` · `reservations/models.py:Reservation.confirmation_code` · `templates/reservations/done.html` | T-PICKUP-001-FUNC-001 → test_ok_accepts_and_saves | OK |
| F-PICKUP-002 | 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다 | `reservations/views.py:reservation_new` · `templates/reservations/new.html` | T-PICKUP-002-FUNC-001 → test_rp2_opening_hours | RP2 |
| F-PICKUP-003 | 픽업은 지금부터 2시간 뒤부터 받는다 | `reservations/views.py:reservation_new` · `templates/reservations/new.html` | T-PICKUP-003-FUNC-001 → test_rp3_lead_time | RP3 |
| F-PICKUP-004 | 픽업 날짜는 오늘부터 7일 이내만 받는다 | `reservations/views.py:reservation_new` · `templates/reservations/new.html` | T-PICKUP-004-FUNC-001 → test_rp4_max_days | RP4 |
| F-PICKUP-005 | 한 번에 1~10개만 받는다 | `reservations/views.py:reservation_new` · `templates/reservations/new.html` | T-PICKUP-005-FUNC-001 → test_rp5_quantity | RP5 |
| F-PICKUP-006 | 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 | `reservations/views.py:reservation_new` · `templates/reservations/new.html` | T-PICKUP-006-FUNC-001 → test_rp6_same_time_limit | RP6 |
| F-PICKUP-007 | 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다 | `reservations/views.py:reservation_new` · `templates/reservations/new.html` | T-PICKUP-007-FUNC-001 → test_prio_one_message | PRIO |
| F-PICKUP-008 | 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 | `reservations/views.py:reservation_new` · `templates/reservations/new.html` | T-PICKUP-008-REG-001 → test_c1_closed_weekday | C1 |
| F-PICKUP-009 | 하루 한도는 시각이 달라도 그날 합계로 센다 | `reservations/views.py:reservation_new` · `templates/reservations/new.html` | T-PICKUP-009-REG-001 → test_c2_day_total | C2 |
| F-PICKUP-010 | 본점 밖 매장도 그 매장의 휴무 요일에 거절하고, 안내에 요일과 매장 이름이 보인다 | `reservations/views.py:reservation_new` | T-PICKUP-010-FUNC-001 → test_n1_store_own_setting<br>T-PICKUP-010-REG-001 → test_c1_other_store_closed_weekday | N1, C1 |
| F-PICKUP-011 | 하루 한도는 같은 매장 · 상품 · 서울 날짜의 예약만 더하고, 따로 정하지 않은 상품은 20개다 | `reservations/views.py:reservation_new` | T-PICKUP-011-FUNC-001 → test_n2_limit_scope<br>T-PICKUP-011-REG-001 → test_c2_default_limit_seoul_day | N2, C2 |
| F-COMMON-002 | 예약 현황 표에 날짜 · 매장 · 상품별 합계와 「한도 초과」가 보인다 | `reservations/status.py:daily_status` · `templates/reservations/_status.html` · `reservations/models.py:PickupSetting.label` | T-COMMON-002-FUNC-001 → test_n3_status_table | N3 |
