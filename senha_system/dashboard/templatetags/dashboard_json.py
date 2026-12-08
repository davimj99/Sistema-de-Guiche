import json

from django import template
from django.utils.html import format_html
from django.utils.safestring import mark_safe

register = template.Library()


@register.simple_tag
def json_script_unicode(value, element_id):
    """Render Unicode JSON while escaping HTML-sensitive script characters."""
    json_text = json.dumps(value, ensure_ascii=False)
    json_text = json_text.replace("<", "\\u003C").replace(">", "\\u003E").replace("&", "\\u0026")
    return format_html(
        '<script id="{}" type="application/json">{}</script>',
        element_id,
        mark_safe(json_text),
    )
