"""문제 2 회원가 — 지킬 기능(회귀 테스트). 고치기 전후 모두 통과해야 한다.

맞는 값은 업무 규칙(docs/rules-2.md, 별점 · 재고는 docs/rules-1.md)으로 계산한 값이다.
장바구니의 골드 단가가 지금 틀리는 입력(정가 4,350원)은 여기서 장바구니를 읽지 않는다 — 재현 테스트 C1이 맡는다.
"""

import re

from django.test import TestCase

from catalog.tests.factories import make_category, make_product, make_store
from catalog.tests.pages import by_name, read_rows
from catalog.tests.pricing_flow import _rows, _text, screen_prices, set_tier

SHOWN_UNIT = ("list", "detail", "order_unit")  # 장바구니를 뺀 단가 화면


class MemberPriceFeatureTest(TestCase):
    def setUp(self):
        self.cake = make_category("케이크", "cake", display_order=1)

    def page(self, url):
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200, f"{url} 응답이 {response.status_code}")
        return response.content.decode("utf-8")

    def product(self, slug, price, **extra):
        return make_product(f"{slug} 빵", self.cake, slug=slug, price=price, **extra)

    def fill_cart(self, tier, items):
        set_tier(self.client, tier)
        self.client.post("/cart/clear/")
        for slug, quantity in items:
            self.client.post(f"/cart/add/{slug}/", {"quantity": quantity})

    def amounts(self, html, total_id):
        lines = {row["slug"]: (row["unit_price"], row["line_total"]) for row in _rows(html, "data-line")}
        return lines, _text(html, total_id)

    def place_order(self):
        return self.client.post("/order/", follow=True).content.decode("utf-8")

    # 기능: 일반 등급에는 모든 화면에서 정가가 보인다 (P1) · F-PRICING-001 · T-PRICING-001-FUNC-001
    def test_p1_basic_tier_sees_list_price(self):
        for slug, price, quantity, shown, total in [
            ("walnut", 4350, 2, "4,350원", "8,700원"),
            ("odd", 2995, 3, "2,995원", "8,985원"),
        ]:
            with self.subTest(tier="basic", price=price):
                self.product(slug, price)  # Given
                seen = screen_prices(self.client, slug, quantity=quantity, tier="basic")  # When
                self.assertEqual(seen, {  # Then
                    "list": shown, "detail": shown, "cart_unit": shown, "cart_line": total, "cart_total": total,
                    "order_unit": shown, "order_total": total, "banner": "",
                })
        with self.subTest(tier="gold", price=4350):  # 같은 상품을 골드로 보면 회원가다
            seen = screen_prices(self.client, "walnut", tier="gold")  # When
            self.assertEqual([seen[key] for key in SHOWN_UNIT], ["3,910원"] * 3)  # Then

    # 기능: 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 (P2) · F-PRICING-002 · T-PRICING-002-FUNC-001
    def test_p2_gold_price_floors_to_10won(self):
        for slug, price, expected, cart_too in [
            ("walnut", 4350, "3,910원", False),  # 장바구니는 C1
            ("butter", 5000, "4,500원", True),
            ("plain", 2990, "2,690원", True),
        ]:
            with self.subTest(price=price):
                self.product(slug, price)  # Given
                seen = screen_prices(self.client, slug, tier="gold")  # When
                keys = SHOWN_UNIT + (("cart_unit",) if cart_too else ())
                self.assertEqual({key: seen[key] for key in keys}, dict.fromkeys(keys, expected))  # Then

    # 기능: 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 (P3) · F-PRICING-003 · T-PRICING-003-FUNC-001
    def test_p3_line_and_total_amounts(self):
        self.product("walnut", 4350)  # Given
        self.product("butter", 5000)
        self.product("plain", 2990)
        walnut = ("3,910원", "7,820원")
        for label, items, lines, total in [
            ("골드 주문 1줄", [("walnut", 2)], {"walnut": walnut}, "7,820원"),
            ("골드 주문 2줄", [("walnut", 2), ("butter", 1)],
             {"walnut": walnut, "butter": ("4,500원", "4,500원")}, "12,320원"),
        ]:
            with self.subTest(label):
                self.fill_cart("gold", items)  # When
                order_page = self.place_order()
                self.assertEqual(self.amounts(order_page, "order-total"), (lines, total))  # Then
        for tier, items, lines, total in [
            ("gold", [("butter", 2), ("plain", 1)],
             {"butter": ("4,500원", "9,000원"), "plain": ("2,690원", "2,690원")}, "11,690원"),
            ("basic", [("walnut", 2), ("butter", 1)],
             {"walnut": ("4,350원", "8,700원"), "butter": ("5,000원", "5,000원")}, "13,700원"),
        ]:
            with self.subTest("장바구니", tier=tier):
                self.fill_cart(tier, items)  # When
                self.assertEqual(self.amounts(self.page("/cart/"), "cart-total"), (lines, total))  # Then

    # 기능: 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 (P4) · F-PRICING-004 · T-PRICING-004-FUNC-001
    def test_p4_banner_shows_applied_rate(self):
        self.product("butter", 5000)  # Given
        self.fill_cart("gold", [("butter", 1)])
        pages = {"주문 완료": self.place_order()}  # When
        for url in ["/", "/products/", "/products/butter/", "/cart/", "/reservations/new/"]:
            pages[url] = self.page(url)
        for label, html in pages.items():
            with self.subTest(screen=label):
                self.assertEqual(_text(html, "member-banner"), "골드 회원 10% 할인")  # Then

    # 기능: 상품명을 누르면 그 상품의 상세 화면으로 간다 (N1) · F-CATALOG-006 · T-CATALOG-006-FUNC-002
    def test_n1_name_link_opens_detail(self):
        bread = make_category("식빵", "bread", display_order=2)  # Given
        make_product("호두 파운드", self.cake, slug="cake-001")
        make_product("우유 식빵", bread, slug="bread-001")
        rows = by_name(read_rows(self.page("/products/")))  # When
        for name, slug in [("호두 파운드", "cake-001"), ("우유 식빵", "bread-001")]:
            with self.subTest(name=name):
                self.assertEqual(rows[name]["href"], f"/products/{slug}/")  # Then
                self.assertEqual(_text(self.page(rows[name]["href"]), "product-name"), name)

    # 기능: 상품 상세의 별점도 목록과 같게 보인다 (N2) · F-CATALOG-008 · T-CATALOG-008-FUNC-002
    def test_n2_detail_rating_same_as_list(self):
        cases = [  # Given
            ("rated", [4, 4, 5, 4, (1, True)], "4.3 (4)"),
            ("none", [], "리뷰 없음"),
            ("down", [4, 4, 5], "4.3 (3)"),
            ("hidden", [(5, True)], "리뷰 없음"),
        ]
        for slug, reviews, _ in cases:
            self.product(slug, 4000, reviews=reviews)
        rows = by_name(read_rows(self.page("/products/")))  # When
        for slug, _, rating in cases:
            with self.subTest(slug=slug):
                detail = self.page(f"/products/{slug}/")
                head = re.search(r"<h2>리뷰\s*<span[^>]*>(.*?)</span>", detail, re.S)
                self.assertEqual((rows[f"{slug} 빵"]["rating"], head and head.group(1).strip()), (rating, rating))  # Then

    # 기능: 상품 상세의 재료와 영업 매장 재고가 보인다 (N3) · F-CATALOG-014 · T-CATALOG-014-FUNC-001
    def test_n3_detail_ingredients_and_open_store_stock(self):
        main, south = make_store("본점"), make_store("강남점")  # Given
        closed = make_store("수원점", is_open=False)
        self.product("full", 4000, ingredients=["호두", "버터", "밀가루", "설탕"],
                     stocks=[(main, 3), (closed, 10), (south, 4)])
        self.product("empty", 4000, stocks=[(closed, 5)])
        for slug, ingredients, stocks in [
            ("full", "밀가루, 버터, 설탕, 호두", ["강남점: 4개", "본점: 3개"]),
            ("empty", "등록된 재료 없음", ["품절"]),
        ]:
            with self.subTest(slug=slug):
                detail = self.page(f"/products/{slug}/")  # When
                found = re.search(r"<p>재료:(.*?)</p>", detail, re.S).group(1)
                block = re.search(r"<h2>영업 중인 매장 재고</h2>(.*?)</div>", detail, re.S).group(1)
                self.assertEqual(re.sub(r"<[^>]+>", "", found).strip(), ingredients)  # Then
                self.assertEqual(re.findall(r"<p[^>]*>(.*?)</p>", block), stocks)

    # 기능: 골드 회원에게는 목록에 회원가 칸이 보이고, 일반 회원에게는 없다 (N4) · F-PRICING-008 · T-PRICING-008-FUNC-002
    def test_n4_member_price_column_only_for_gold(self):
        self.product("walnut", 4350)  # Given
        self.product("butter", 5000)
        for tier, expected in [
            ("basic", {"walnut": None, "butter": None}),
            ("gold", {"walnut": "3,910원", "butter": "4,500원"}),
            ("basic", {"walnut": None, "butter": None}),
        ]:
            with self.subTest(tier=tier):
                set_tier(self.client, tier)  # When
                rows = read_rows(self.page("/products/"))
                self.assertEqual({row["slug"]: row.get("member_price") for row in rows}, expected)  # Then

    # 기능: 머리글에서 회원 등급을 골라 적용한다 (N5) · F-COMMON-001 · T-COMMON-001-FUNC-001
    def test_n5_header_tier_select_applies(self):
        self.product("butter", 5000)  # Given
        here = "/products/?category=cake"
        for chosen, selected, banner in [
            ("gold", "gold", True),
            ("vip", "gold", True),  # 없는 등급은 무시한다
            ("basic", "basic", False),
        ]:
            with self.subTest(chosen=chosen):
                response = self.client.post("/member/tier/", {"tier": chosen, "next": here}, follow=True)  # When
                html = response.content.decode("utf-8")
                self.assertEqual(response.redirect_chain, [(here, 302)])  # Then
                self.assertEqual(re.findall(r'<option value="(\w+)"\s+selected', html), [selected])
                self.assertEqual('id="member-banner"' in html, banner)
