# Markdown Formatting Showcase

This page tests all GitHub-flavored Markdown features supported by your RSSTRP Browser.

[← Back to Home](rsstrp://welcome.tar.go/index.md)

---

## Inline Formatting & Lists

* **Bold text**, *italic text*, and ***bold italic text***
* Inline code like `resolve_github_page(base_url, page)`
* Protocol links like [Protocol Guide](rsstrp://welcome.tar.go/guide.md)
* External links like [GitHub](https://github.com) (opens in your default system browser)

1. Ordered list item one
2. Ordered list item two
3. Ordered list item three

---

## Fenced Code Block

```python
def parse_rsstrp(url):
    url = url.strip().removeprefix("rsstrp://")
    site, _, page = url.partition("/")
    if not site.endswith(".tar.go"):
        site += ".tar.go"
    return site, page
```

---

## Tables & Blockquotes

| Component | Engine | Capabilities |
| :--- | :--- | :--- |
| Markdown Pages | `python-markdown` | Tables, fenced code, lists, blockquotes |
| Web Pages | `pywebview` | Full HTML5, CSS3, JavaScript, online CDNs |
| Hosting | GitHub Raw | Zero-server static & dynamic web apps |

> "The best architecture is the simplest one that solves the problem cleanly."
