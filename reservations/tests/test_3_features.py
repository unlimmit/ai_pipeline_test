"""문제 3 회귀 테스트 — 지킬 기능(harness/CONTRACT-3.md). 고치기 전후 모두 통과해야 한다.

지금 시각은 2026-12-01(화) 14:00. 픽업 날짜는 화~토요일로 잡는다.
월 · 일요일은 고치기 전후의 결과가 같은 경우에만 쓴다.
"""

import re

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity, Reservation
from reservations.tests.flow import at, frozen_now, make_pickup_store, reserve, saved_counts

NOW = "2026-12-01 14:00"
MSG_QUANTITY = "한 번에 1~10개까지 예약할 수 있습니다."
MSG_DAYS = "픽업은 오늘부터 7일 이내로만 예약할 수 있습니다."
MSG_HOURS = "픽업 시각은 08:00~19:30 사이여야 합니다."
MSG_LEAD = "픽업은 지금부터 2시간 뒤부터 예약할 수 있습니다."
MSG_OVER = "선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 {}개)."
DONE = "예약 완료"


class PickupFeatureTest(TestCase):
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

    # 기능: 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 (OK) · F-PICKUP-001 · T-PICKUP-001-FUNC-001
    def test_ok_accepts_and_saves(self):
        # Given: setUp의 본점 · 상품
        with frozen_now(NOW):
            # When
            result = reserve(self.client, self.store, "walnut-campagne", 2, "2026-12-02", "11:00")
        # Then
        self.assertRegex(result["message"], r"^예약 완료: 확인 번호 P\d{5}$")
        self.assertEqual(saved_counts(), {"reservations": 1, "notifications": 1})

    # 기능: 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다 (RP2) · F-PICKUP-002 · T-PICKUP-002-FUNC-001
    def test_rp2_opening_hours(self):
        with frozen_now(NOW):
            for time, expected in [("19:30", DONE), ("19:31", MSG_HOURS), ("08:00", DONE), ("07:59", MSG_HOURS)]:
                with self.subTest(time=time):
                    self.check(expected, 2, "2026-12-02", time)  # Given · When · Then

    # 기능: 픽업은 지금부터 2시간 뒤부터 받는다 (RP3) · F-PICKUP-003 · T-PICKUP-003-FUNC-001
    def test_rp3_lead_time(self):
        with frozen_now(NOW):
            for time, expected in [("16:00", DONE), ("15:59", MSG_LEAD)]:
                with self.subTest(time=time):
                    self.check(expected, 2, "2026-12-01", time)  # Given · When · Then

    # 기능: 픽업 날짜는 오늘부터 7일 이내만 받는다 (RP4) · F-PICKUP-004 · T-PICKUP-004-FUNC-001
    def test_rp4_max_days(self):
        with frozen_now(NOW):
            for date, expected in [("2026-12-08", DONE), ("2026-12-09", MSG_DAYS), ("2026-11-30", MSG_DAYS)]:
                with self.subTest(date=date):
                    self.check(expected, 2, date, "18:00")  # Given · When · Then

    # 기능: 한 번에 1~10개만 받는다 (RP5) · F-PICKUP-005 · T-PICKUP-005-FUNC-001
    def test_rp5_quantity(self):
        with frozen_now(NOW):
            for quantity, expected in [(1, DONE), (10, DONE), (0, MSG_QUANTITY), (11, MSG_QUANTITY)]:
                with self.subTest(quantity=quantity):
                    self.check(expected, quantity, "2026-12-02", "11:00")  # Given · When · Then

    # 기능: 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 (RP6) · F-PICKUP-006 · T-PICKUP-006-FUNC-001
    def test_rp6_same_time_limit(self):
        with frozen_now(NOW):
            for quantity, expected in [(2, DONE), (3, MSG_OVER.format(2))]:
                with self.subTest(quantity=quantity):
                    # Given: 한도 12개, 같은 시각에 10개
                    slug = f"limit-{quantity}"
                    product = make_product(slug, self.category, slug=slug)
                    DailyCapacity.objects.create(store=self.store, product=product, daily_limit=12)
                    self.check(DONE, 10, "2026-12-02", "11:00", slug=slug)
                    # When · Then
                    self.check(expected, quantity, "2026-12-02", "11:00", slug=slug)

    # 기능: 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다 (PRIO) · F-PICKUP-007 · T-PICKUP-007-FUNC-001
    def test_prio_one_message(self):
        # Given: 오늘 15:00과 12-02 11:00은 한도(1개)를 이미 채웠다
        DailyCapacity.objects.create(store=self.store, product=self.product, daily_limit=1)
        for pickup in ("2026-12-01 15:00", "2026-12-02 11:00", "2026-12-02 19:31"):
            Reservation.objects.create(store=self.store, product=self.product, quantity=1, pickup_at=at(pickup), created_at=at(NOW))
        rows = [
            ("수량+날짜+영업시간", 11, "2026-12-09", "07:59", MSG_QUANTITY),
            ("수량+휴무일", 11, "2026-12-07", "11:00", MSG_QUANTITY),
            ("날짜+영업시간", 2, "2026-12-09", "07:59", MSG_DAYS),
            ("날짜+휴무일", 2, "2026-12-14", "11:00", MSG_DAYS),
            ("영업시간+2시간", 2, "2026-12-01", "07:59", MSG_HOURS),
            ("영업시간+한도", 2, "2026-12-02", "19:31", MSG_HOURS),
            ("2시간+한도", 2, "2026-12-01", "15:00", MSG_LEAD),
        ]
        with frozen_now(NOW):
            for case, quantity, date, time, expected in rows:
                with self.subTest(case=case):
                    self.check(expected, quantity, date, time)  # When · Then

    # 기능: 본점 밖의 매장은 본점이 아니라 자기 매장의 휴무 요일 설정을 따른다 (N1) · F-PICKUP-010 · T-PICKUP-010-FUNC-001
    def test_n1_store_own_setting(self):
        # Given: 목요일 휴무 매장(본점은 월요일 휴무)
        other = make_pickup_store("강남점", opens=8, closes=20, closed_weekday=3)
        with frozen_now(NOW):
            for date in ("2026-12-06", "2026-12-07"):
                with self.subTest(date=date):
                    self.check(DONE, 2, date, "11:00", store=other)  # When · Then

    # 기능: 하루 한도는 같은 매장 · 상품 · 서울 날짜의 예약만 더하고, 따로 정하지 않은 상품은 20개다 (N2) · F-PICKUP-011 · T-PICKUP-011-FUNC-001
    def test_n2_limit_scope(self):
        with frozen_now(NOW):
            with self.subTest(case="한도를 정하지 않은 상품은 20개"):
                # Given
                make_product("기본 한도 빵", self.category, slug="default-limit")
                self.check(DONE, 10, "2026-12-02", "11:00", slug="default-limit")
                # When · Then
                self.check(DONE, 10, "2026-12-02", "11:00", slug="default-limit")
                self.check(MSG_OVER.format(0), 1, "2026-12-02", "11:00", slug="default-limit")
            with self.subTest(case="다른 매장 · 상품 · 날짜는 세지 않는다"):
                # Given: 본점 · 호두 깜빠뉴 · 12-02만 한도 12개. 나머지 예약은 모두 그 묶음 밖이다
                DailyCapacity.objects.create(store=self.store, product=self.product, daily_limit=12)
                other = make_pickup_store("강남점", opens=8, closes=20, closed_weekday=0)
                make_product("다른 빵", self.category, slug="other-bread")
                self.check(DONE, 10, "2026-12-02", "11:00", store=other)
                self.check(DONE, 10, "2026-12-02", "11:00", slug="other-bread")
                self.check(DONE, 10, "2026-12-03", "08:00")  # 서울 12-03 08:00은 UTC로는 12-02다
                self.check(DONE, 10, "2026-12-01", "19:00")
                # When · Then
                self.check(DONE, 10, "2026-12-02", "11:00")

    # 기능: 예약 현황 표에 날짜 · 매장 · 상품별 합계와 「한도 초과」가 보인다 (N3) · F-COMMON-002 · T-COMMON-002-FUNC-001
    def test_n3_status_table(self):
        # Given: 한도 12개. 12-02는 합계 12(한도와 같음), 12-03은 13(한도 + 1)
        DailyCapacity.objects.create(store=self.store, product=self.product, daily_limit=12)
        for pickup, quantity in [("2026-12-02 08:00", 10), ("2026-12-03 11:00", 10), ("2026-12-03 12:00", 3)]:
            Reservation.objects.create(
                store=self.store, product=self.product, quantity=quantity, pickup_at=at(pickup), created_at=at(NOW)
            )
        with frozen_now(NOW):
            self.check(DONE, 2, "2026-12-02", "11:00")
            # When
            html = self.client.get("/reservations/new/").content.decode("utf-8")
        # Then
        table = re.search(r'id="reservation-status">(.*?)</table>', html, flags=re.S).group(1)
        rows = [
            [" ".join(re.sub(r"<[^>]+>", "", cell).split()) for cell in re.findall(r"<td[^>]*>(.*?)</td>", row, flags=re.S)]
            for row in re.findall(r"<tr>(.*?)</tr>", table, flags=re.S)
            if "<td" in row
        ]
        store = "본점 (08:00~20:00, 월요일 휴무)"
        self.assertEqual(
            rows,
            [
                ["12-02(수)", store, "호두 깜빠뉴", "12개", "12개", "정상"],
                ["12-03(목)", store, "호두 깜빠뉴", "13개", "12개", "한도 초과"],
            ],
        )
