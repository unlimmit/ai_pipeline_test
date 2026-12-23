"""회원가 규칙(docs/rules-2.md)을 한 곳에 둔다. 화면 코드는 여기를 부른다."""

from django.conf import settings


def discount_rate(tier):
    """회원 등급의 할인율(%). 설정을 부를 때마다 읽는다."""
    return settings.MEMBER_DISCOUNT_RATES[tier]


def member_price(price, tier):
    """정가에서 할인율만큼 깎고 10원 미만을 버린다. 할인이 없는 등급은 정가 그대로다."""
    rate = discount_rate(tier)
    if not rate:
        return price
    return price * (100 - rate) // 100 // 10 * 10
