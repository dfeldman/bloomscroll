from app.services.sanitize import html_to_text, make_excerpt, sanitize_html
from app.services.tags import normalize_tag


def test_scripts_styles_handlers_removed():
    out = sanitize_html('<p style="color:red" class="x" onclick="evil()">Hi</p><script>alert(1)</script>'
                        '<style>p{}</style><a href="javascript:alert(1)">bad</a>')
    assert "script" not in out and "alert" not in out
    assert "style" not in out and "class" not in out and "onclick" not in out
    assert "<p>Hi</p>" in out
    assert "javascript" not in out


def test_relative_urls_absolutized_and_link_attrs():
    out = sanitize_html('<a href="/post/2">next</a><img src="img/a.jpg" width="600">',
                        "https://blog.example.com/2026/post-1")
    assert 'href="https://blog.example.com/post/2"' in out
    assert 'src="https://blog.example.com/2026/img/a.jpg"' in out
    assert 'rel="noopener noreferrer"' in out and 'target="_blank"' in out
    assert 'loading="lazy"' in out


def test_protocol_relative_and_lazy_src():
    out = sanitize_html('<img src="data:image/gif;base64,R0lG" data-src="//cdn.example.com/x.jpg">',
                        "https://site.example/")
    assert 'src="https://cdn.example.com/x.jpg"' in out


def test_tracking_pixels_and_feedflare_removed():
    html = ('<p>Body</p><img src="https://t.example.net/open.gif" width="1" height="1">'
            '<img src="https://pixel.wp.com/g.gif?x=1">'
            '<div class="feedflare"><a href="http://feeds.feedburner.com/~ff/x?a=1">'
            '<img src="http://feeds.feedburner.com/~ff/x?d=2"></a></div>'
            '<img src="http://feeds.feedburner.com/~r/foo/~4/abc">')
    out = sanitize_html(html, "https://x.example/")
    assert "img" not in out
    assert "feedburner" not in out
    assert "<p>Body</p>" in out


def test_picture_becomes_img():
    out = sanitize_html('<picture><source srcset="/a-400.webp 400w, /a-1200.webp 1200w">'
                        '<img src="/a.jpg" alt="A"></picture>', "https://s.example/")
    assert "picture" not in out and "source" not in out
    assert 'src="https://s.example/a.jpg"' in out


def test_iframes_only_for_youtube_vimeo():
    out = sanitize_html('<iframe src="https://www.youtube.com/embed/abc123"></iframe>'
                        '<iframe src="https://player.vimeo.com/video/42"></iframe>'
                        '<iframe src="https://evil.example/frame"></iframe>')
    assert out.count("<iframe") == 2
    assert "sandbox=" in out
    assert "evil.example/frame" in out and out.count("Embedded content") == 1  # replaced by a link


def test_tables_lists_code_kept():
    out = sanitize_html("<table><tr><td>1</td></tr></table><ul><li>a</li></ul><pre><code>x=1</code></pre>"
                        "<blockquote>q</blockquote><figure><img src='https://a.example/i.png'><figcaption>c</figcaption></figure>")
    for tag in ("<table>", "<li>", "<pre>", "<code>", "<blockquote>", "<figure>", "<figcaption>"):
        assert tag in out


def test_empty_input():
    assert sanitize_html(None) == ""
    assert sanitize_html("   ") == ""
    assert html_to_text(None) == ""
    assert make_excerpt(None) == ""


def test_html_to_text():
    assert html_to_text("<p>Fish &amp; chips</p><p>a&nbsp;b<br>c</p><script>x()</script>") == "Fish & chips a b c"


def test_make_excerpt_word_boundary():
    text = "<p>" + " ".join(f"word{i}" for i in range(200)) + "</p>"
    ex = make_excerpt(text, 100)
    assert len(ex) <= 100
    assert ex.endswith("…")
    assert ex[:-1].split()[-1].startswith("word")  # not cut mid-word
    full = ex[:-1].split()
    assert all(w == f"word{i}" for i, w in enumerate(full))
    assert make_excerpt("<p>short</p>") == "short"


def test_normalize_tag():
    assert normalize_tag("  Machine   Learning ") == "machine-learning"
    assert normalize_tag("Rockets &amp; Launches") == "rockets-&-launches"
    assert normalize_tag("Uncategorized") is None
    assert normalize_tag("") is None
    assert normalize_tag("12345") is None
    assert normalize_tag("Tech/AI") == "ai"
    assert len(normalize_tag("x" * 100)) <= 48
