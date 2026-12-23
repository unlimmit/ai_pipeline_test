"""회원가 칸과 할인 배너에 쓰는 템플릿 필터 · 태그. 계산은 catalog/pricing.py가 한다.

    {% load member %}
    {{ product.price|member_price:member_tier|won }}
    {% discount_rate member_tier as rate %}
"""

from django import template

from catalog import pricing

register = template.Library()
register.filter("member_price", pricing.member_price)
register.simple_tag(pricing.discount_rate, name="discount_rate")
