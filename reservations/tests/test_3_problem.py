"""문제 3 재현 테스트(harness/CONTRACT-3.md). 고치기 전에는 실패가 정상, 고친 뒤 통과해야 한다.

지금 시각은 2026-12-01(화) 14:00.
"""

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity
from reservations.tests.flow import frozen_now, make_pickup_store, reserve, saved_counts

NOW = "2026-12-01 14:00"
MSG_OVER = "선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 {}개)."
DONE = "예약 완료"


class PickupProblemTest(TestCase):
    def setUp(self):
        self.store = make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)
        self.category = make_category()
        self.product = make_product("호두 깜빠뉴", self.category, slug="walnut-campagne")

    def check(self, expected, quantity, date, time, store=None, slug="walnut-campagne"):
        """예약을 보내고 화면 안내와 저장된 수(받으면 1건씩 늘고, 거절하면 그대로)를 확인한다."""
        before = saved_counts()
        result = reserve(self.client, store or self.store, slug, quantity, date, time)
        added = 1 if expected == DONE else 0
        if expected == DONE:
            self.assertTrue(result["ok"], f"{date} {time} {quantity}개: 받아야 하는데 「{result['message']}」")
        else:
            self.assertEqual(result["message"], expected, f"{date} {time} {quantity}개: 「{result['message']}」")
        self.assertEqual(
            saved_counts(),
            {key: count + added for key, count in before.items()},
            f"{date} {time} {quantity}개: 저장된 예약 · 알림 수가 다르다",
        )

    # 기능: 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 (C1) · F-PICKUP-008 · T-PICKUP-008-REG-001
    def test_c1_closed_weekday(self):
        closed = "선택한 날(월요일)은 본점 휴무일입니다."
        with frozen_now(NOW):
            for date, time, expected in [
                ("2026-12-07", "11:00", closed),
                ("2026-12-06", "11:00", DONE),
                ("2026-12-07", "07:59", closed),  # 휴무 안내가 영업시간 안내보다 앞선다
            ]:
                with self.subTest(date=date, time=time):
                    self.check(expected, 2, date, time)  # Given · When · Then

    # 기능: 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 (C1) · F-PICKUP-010 · T-PICKUP-010-REG-001
    def test_c1_other_store_closed_weekday(self):
        # Given: 목요일 휴무 매장
        other = make_pickup_store("강남점", opens=8, closes=20, closed_weekday=3)
        with frozen_now(NOW):
            for date, expected in [("2026-12-03", "선택한 날(목요일)은 강남점 휴무일입니다."), ("2026-12-02", DONE)]:
                with self.subTest(date=date):
                    self.check(expected, 2, date, "11:00", store=other)  # When · Then

    # 기능: 하루 한도는 시각이 달라도 그날 합계로 센다 (C2) · F-PICKUP-009 · T-PICKUP-009-REG-001
    def test_c2_day_total(self):
        with frozen_now(NOW):
            for quantity, expected in [(3, MSG_OVER.format(2)), (2, DONE)]:
                with self.subTest(quantity=quantity):
                    # Given: 한도 12개, 같은 날 11:00에 10개
                    slug = f"limit-{quantity}"
                    product = make_product(slug, self.category, slug=slug)
                    DailyCapacity.objects.create(store=self.store, product=product, daily_limit=12)
                    self.check(DONE, 10, "2026-12-02", "11:00", slug=slug)
                    # When · Then
                    self.check(expected, quantity, "2026-12-02", "12:00", slug=slug)

    # 기능: 하루 한도는 시각이 달라도 그날 합계로 센다 (C2) · F-PICKUP-011 · T-PICKUP-011-REG-001
    def test_c2_default_limit_seoul_day(self):
        with frozen_now(NOW):
            # Given: 한도를 정하지 않은 상품(20개), 같은 서울 날짜의 08:00 · 11:00에 10개씩
            self.check(DONE, 10, "2026-12-02", "08:00")
            self.check(DONE, 10, "2026-12-02", "11:00")
            # When · Then
            self.check(MSG_OVER.format(0), 1, "2026-12-02", "19:30")
