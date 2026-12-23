"""문제 1 상품 목록 — 재현 테스트. 고치기 전에는 실패가 정상이고, 고친 뒤에는 통과해야 한다."""

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext

from catalog.tests.factories import make_category, make_products, make_store
from catalog.tests.pages import read_rows


class ProductListQueryTest(TestCase):
    def count_queries(self, url, products):
        with CaptureQueriesContext(connection) as captured:
            response = self.client.get(url)
        self.assertEqual(len(read_rows(response.content)), products)
        return len(captured.captured_queries)

    # 목록을 여는 쿼리 수가 상품 수와 무관하다 · F-CATALOG-013 · T-CATALOG-013-REG-001
    def test_g1_query_count_does_not_grow(self):
        category = make_category("케이크", "cake")
        stores = [make_store(), make_store(), make_store(is_open=False)]
        urls = {"전체": "/products/", "종류 선택": "/products/?category=cake"}
        make_products(5, category, stores)
        few = {name: self.count_queries(url, 5) for name, url in urls.items()}
        make_products(20, category, stores)
        many = {name: self.count_queries(url, 25) for name, url in urls.items()}
        for name in urls:
            with self.subTest(화면=name):
                message = (f"{name}: 상품 5개 → 쿼리 {few[name]}개, 상품 25개 → 쿼리 {many[name]}개"
                           f"({many[name] - few[name]}개 증가)")
                self.assertEqual(many[name], few[name], message)
                self.assertLessEqual(many[name], 8, message)
