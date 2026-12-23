"""기능 ID · 테스트 ID 검사(문제 2를 검사할 때 함께 돈다). 내용은 catalog/tests/ids.py."""

from django.test import SimpleTestCase

from catalog.tests.ids import IdChecks


class FeatureIdTest(IdChecks, SimpleTestCase):
    pass
