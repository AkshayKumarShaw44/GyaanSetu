from django import template
from django.utils.html import escape
from django.utils.safestring import mark_safe
import markdown

register = template.Library()


@register.filter(name='render_markdown')
def render_markdown(value):
    """
    Safely renders academic Markdown content into HTML.
    Raw HTML is escaped first to prevent XSS attacks while preserving
    Markdown formatting, fenced code blocks, lists, and tables.
    """
    if not value:
        return ''
    escaped_text = escape(value)
    html = markdown.markdown(
        escaped_text,
        extensions=['fenced_code', 'tables', 'nl2br', 'sane_lists']
    )
    return mark_safe(html)


@register.filter(name='get_item')
def get_item(dictionary, key):
    """Safely retrieve a key from a dictionary in templates."""
    if isinstance(dictionary, dict):
        return dictionary.get(key)
    return None


@register.filter(name='split_csv')
def split_csv(value):
    """Split a comma-separated string into trimmed items."""
    if not value:
        return []
    return [item.strip() for item in str(value).split(',') if item.strip()]
