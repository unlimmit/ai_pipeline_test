"""문제 1 상품 목록 — 지킬 기능(회귀 테스트). 고치기 전후 모두 통과해야 한다.

맞는 값은 업무 규칙(docs/rules-1.md, 회원가는 docs/rules-2.md)으로 계산한 값이다.
"""

import re

from django.test import TestCase

from catalog.models import Review, Stock
from catalog.tests.factories import make_category, make_product, make_store
from catalog.tests.pages import by_name, names, read_rows

RATING_HEAD = re.compile(r"<h2>리뷰\s*<span[^>]*>(.*?)</span>", re.S)
ROW_COUNT = re.compile(r'id="row-count">([^<]*)<')


class ProductListFeatureTest(TestCase):
    def setUp(self):
        # 종류는 표시 순서와 반대로 만든다
        self.bread = make_category("식빵", "bread", display_order=2)
        self.cake = make_category("케이크", "cake", display_order=1)
        self.open1 = make_store("본점")
        self.open2 = make_store("강남점")
        self.closed = make_store("수원점", is_open=False)

    def page(self, url="/products/"):
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200, f"{url} 응답이 {response.status_code}")
        return response.content.decode("utf-8")

    def rows(self, url="/products/"):
        return read_rows(self.page(url))

    def detail_rating(self, slug):
        found = RATING_HEAD.search(self.page(f"/products/{slug}/"))
        self.assertIsNotNone(found, f"{slug} 상세에 리뷰 제목이 없다")
        return " ".join(found.group(1).split())

    def make_rated_products(self):
        make_product("숨김 있는 빵", self.cake, slug="rated", reviews=[4, 4, 5, 4, (1, True)],
                     stocks=[(self.open1, 2)])
        make_product("리뷰 없는 빵", self.cake, slug="none")
        make_product("리뷰 하나 빵", self.cake, slug="one", reviews=[5])
        make_product("숨김만 있는 빵", self.cake, slug="hidden", reviews=[(5, True)])
        make_product("내림 빵", self.cake, slug="down", reviews=[4, 4, 5])
        return {
            "down": ("내림 빵", "4.3 (3)"),
            "rated": ("숨김 있는 빵", "4.3 (4)"),
            "none": ("리뷰 없는 빵", "리뷰 없음"),
            "one": ("리뷰 하나 빵", "5.0 (1)"),
            "hidden": ("숨김만 있는 빵", "리뷰 없음"),
        }

    # 판매 중인 상품만 목록에 보인다 · F-CATALOG-001 · T-CATALOG-001-FUNC-001
    def test_r1_only_active_products(self):
        for i in range(1, 6):
            make_product(f"판매 {i}", self.cake)
        make_product("판매 중지 빵", self.cake, is_active=False)
        for url in ["/products/", "/products/?category=cake"]:
            with self.subTest(url=url):
                self.assertEqual(names(self.rows(url)), [f"판매 {i}" for i in range(1, 6)])

    # 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다 · F-CATALOG-002 · T-CATALOG-002-FUNC-001
    def test_r2_order_by_category_then_name(self):
        make_product("우유 식빵", self.bread)
        make_product("호두 롤", self.cake)
        make_product("건포도 식빵", self.bread)
        make_product("녹차 롤", self.cake)
        self.assertEqual(names(self.rows()), ["녹차 롤", "호두 롤", "건포도 식빵", "우유 식빵"])

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다 · F-CATALOG-003 · T-CATALOG-003-FUNC-001
    def test_r3_ingredients_sorted_and_shortened(self):
        make_product("재료 셋", self.cake, ingredients=["호두", "버터", "밀가루"])
        make_product("재료 넷", self.cake, ingredients=["호두", "버터", "밀가루", "설탕"])
        make_product("재료 다섯", self.cake, ingredients=["호두", "버터", "밀가루", "설탕", "달걀"])
        rows = by_name(self.rows())
        self.assertEqual(rows["재료 셋"]["ingredients"], "밀가루, 버터, 호두")
        self.assertEqual(rows["재료 넷"]["ingredients"], "밀가루, 버터, 설탕 외 1개")
        self.assertEqual(rows["재료 다섯"]["ingredients"], "달걀, 밀가루, 버터 외 2개")

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다 · F-CATALOG-004 · T-CATALOG-004-FUNC-001
    def test_r4_stock_counts_open_stores_only(self):
        make_product("재고 영", self.cake, stocks=[(self.open1, 0)])
        make_product("재고 하나", self.cake, stocks=[(self.open1, 1)])
        make_product("재고 합", self.cake, stocks=[(self.open1, 3), (self.open2, 4), (self.closed, 10)],
                     reviews=[4, 4, 5, 4])
        make_product("휴업만", self.cake, stocks=[(self.closed, 5)])
        make_product("재고 행 없음", self.cake)
        rows = by_name(self.rows())
        expected = {"재고 영": "품절", "재고 하나": "1개", "재고 합": "7개", "휴업만": "품절", "재고 행 없음": "품절"}
        self.assertEqual({name: rows[name]["stock"] for name in expected}, expected)

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다 · F-CATALOG-005 · T-CATALOG-005-FUNC-001
    def test_r5_rating_without_hidden_reviews(self):
        expected = self.make_rated_products()
        rows = by_name(self.rows())
        self.assertEqual({name: rows[name]["rating"] for name, _ in expected.values()}, dict(expected.values()))

    # 상품명을 누르면 그 상품의 상세 화면으로 간다 · F-CATALOG-006 · T-CATALOG-006-FUNC-001
    def test_r6_name_links_to_detail(self):
        make_product("호두 파운드", self.cake, slug="cake-001")
        make_product("우유 식빵", self.bread, slug="bread-001")
        rows = by_name(self.rows())
        for name, slug in [("호두 파운드", "cake-001"), ("우유 식빵", "bread-001")]:
            with self.subTest(name=name):
                self.assertEqual(rows[name]["href"], f"/products/{slug}/")
                self.assertIn(f'<h1 id="product-name">{name}</h1>', self.page(rows[name]["href"]))

    # 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다 · F-CATALOG-007 · T-CATALOG-007-FUNC-001
    def test_r7_changes_show_on_next_request(self):
        product = make_product("바뀌는 빵", self.cake, stocks=[(self.open1, 3), (self.open2, 4)], reviews=[4])
        before = self.rows()[0]
        self.assertEqual((before["stock"], before["rating"]), ("7개", "4.0 (1)"))

        Stock.objects.filter(product=product, store=self.open1).update(quantity=8)
        Review.objects.create(product=product, rating=5)
        after = self.rows()[0]
        self.assertEqual((after["stock"], after["rating"]), ("12개", "4.5 (2)"))

        Stock.objects.filter(product=product).update(quantity=0)
        Review.objects.filter(product=product).update(is_hidden=True)
        emptied = self.rows()[0]
        self.assertEqual((emptied["stock"], emptied["rating"]), ("품절", "리뷰 없음"))

    # 상품 상세의 별점도 목록과 같게 보인다 · F-CATALOG-008 · T-CATALOG-008-FUNC-001
    def test_r8_detail_rating_same_as_list(self):
        expected = self.make_rated_products()
        rows = by_name(self.rows())
        for slug, (name, rating) in expected.items():
            with self.subTest(name=name):
                self.assertEqual((rows[name]["rating"], self.detail_rating(slug)), (rating, rating))

    # 목록의 종류 칸에 그 상품의 종류 이름이 보인다 · F-CATALOG-009 · T-CATALOG-009-FUNC-001
    def test_r9_category_column(self):
        make_product("호두 롤", self.cake)
        make_product("우유 식빵", self.bread)
        rows = by_name(self.rows())
        self.assertEqual((rows["호두 롤"]["category"], rows["우유 식빵"]["category"]), ("케이크", "식빵"))

    # 종류를 고르면 그 종류만 보이고, 없는 종류는 찾을 수 없다(404) · F-CATALOG-010 · T-CATALOG-010-FUNC-001
    def test_r10_category_filter(self):
        make_product("호두 롤", self.cake)
        make_product("우유 식빵", self.bread)
        self.assertEqual(names(self.rows("/products/?category=cake")), ["호두 롤"])
        self.assertEqual(names(self.rows("/products/?category=bread")), ["우유 식빵"])
        self.assertEqual(self.client.get("/products/?category=nope").status_code, 404)

    # 제목에 목록의 상품 개수가 보인다 · F-CATALOG-011 · T-CATALOG-011-FUNC-001
    def test_r11_row_count_in_heading(self):
        self.assertEqual(ROW_COUNT.search(self.page()).group(1), "0개")
        make_product("호두 롤", self.cake)
        make_product("우유 식빵", self.bread)
        make_product("판매 중지 빵", self.cake, is_active=False)
        self.assertEqual(ROW_COUNT.search(self.page()).group(1), "2개")
        self.assertEqual(ROW_COUNT.search(self.page("/products/?category=cake")).group(1), "1개")

    # 골드 회원에게는 목록에 회원가 칸이 보이고, 일반 회원에게는 없다 · F-PRICING-008 · T-PRICING-008-FUNC-001
    def test_r12_gold_member_price_column(self):
        make_product("호두 롤", self.cake, price=4000)
        self.assertNotIn("member_price", self.rows()[0])
        self.client.post("/member/tier/", {"tier": "gold"})
        row = self.rows()[0]
        self.assertEqual((row["price"], row.get("member_price")), ("4,000원", "3,600원"))

    # 판매 중인 상품이 없으면 안내 문구가 보인다 · F-CATALOG-012 · T-CATALOG-012-FUNC-001
    def test_r13_empty_message(self):
        message = "판매 중인 상품이 없습니다."
        self.assertIn(message, self.page())
        make_product("판매 중지 빵", self.cake, is_active=False)
        self.assertIn(message, self.page())
        make_product("호두 롤", self.cake)
        self.assertNotIn(message, self.page())
