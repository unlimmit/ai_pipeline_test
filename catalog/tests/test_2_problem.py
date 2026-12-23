"""문제 2 회원가 — 문제 재현 테스트. 고치기 전에는 실패가 정상이고, 고친 뒤 통과해야 한다.

맞는 값은 업무 규칙(docs/rules-2.md)으로 계산한 값이다.
"""

from django.test import TestCase, override_settings

from catalog.tests.factories import make_category, make_product
from catalog.tests.pricing_flow import screen_prices
from harness.problems.p2_member_price import describe_follow, follow_report, source_report


class MemberPriceProblemTest(TestCase):
    def setUp(self):
        self.bread = make_category("하드빵", "hard", display_order=1)

    # 기능: 장바구니 단가도 상세 화면의 회원가와 같다 (C1) · F-PRICING-005 · T-PRICING-005-REG-001
    def test_c1_cart_price_matches_detail(self):
        for slug, price, unit, total in [
            ("walnut-campagne", 4350, "3,910원", "7,820원"),
            ("odd", 2995, "2,690원", "5,380원"),
        ]:
            with self.subTest(price=price):
                make_product(f"{slug} 빵", self.bread, slug=slug, price=price)  # Given
                seen = screen_prices(self.client, slug, quantity=2, tier="gold")  # When
                self.assertEqual(  # Then
                    (seen["detail"], seen["cart_unit"], seen["cart_total"], seen["order_total"]),
                    (unit, unit, total, total),
                    f"정가 {price}원: 장바구니 단가 {seen['cart_unit']} · 상세 회원가 {seen['detail']}",
                )

    # 기능: 할인율 설정만 바꾸면 다섯 화면이 모두 따라간다 (G1) · F-PRICING-006 · T-PRICING-006-REG-001
    def test_g1_all_screens_follow_setting(self):
        make_product("호두 깜빠뉴", self.bread, slug="walnut-campagne", price=4350)  # Given
        with override_settings(MEMBER_DISCOUNT_RATES={"basic": 0, "gold": 15}):
            seen = screen_prices(self.client, "walnut-campagne", quantity=2, tier="gold")  # When
        report = follow_report(seen)
        self.assertTrue(all(ok for ok, _ in report.values()), describe_follow(report))  # Then

    # 기능: 할인율은 설정 한 곳에서만 읽고, 화면 코드에 숫자를 적지 않는다 (G2) · F-PRICING-007 · T-PRICING-007-REG-001
    def test_g2_single_setting_read_and_no_literals(self):
        found = source_report()  # When
        self.assertEqual(  # Then
            (len(found["setting_reads"]), len(found["literals"])),
            (1, 0),
            f"설정 참조 {len(found['setting_reads'])}곳 · 하드코딩 {len(found['literals'])}곳",
        )
