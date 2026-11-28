"""tools/build.py keeps the shared header, footer, tab bar and Pull up sheet in sync from partials/."""
import os, re, shutil, subprocess, sys
import pytest
from conftest import ROOT, PAGES


def run(root, *args):
    return subprocess.run([sys.executable, os.path.join(root, "tools", "build.py"), *args], capture_output=True, text=True)


@pytest.fixture
def copy(tmp_path):
    """A scratch copy of just what the build script touches."""
    for name in ["tools", "partials", "blog"]:
        shutil.copytree(os.path.join(ROOT, name), tmp_path / name, ignore=shutil.ignore_patterns("__pycache__"))
    for p in PAGES:
        if "/" not in p:
            shutil.copy(os.path.join(ROOT, p), tmp_path / p)
    return str(tmp_path)


def read(root, page):
    return open(os.path.join(root, page), encoding="utf-8").read()


def test_every_page_is_up_to_date():
    r = run(ROOT, "--check")
    assert r.returncode == 0, r.stdout + r.stderr


def test_editing_a_partial_reaches_every_page(copy):
    path = os.path.join(copy, "partials", "footer.html")
    text = open(path, encoding="utf-8").read()
    assert "Acts2Fellowship NC · a college ministry" in text
    open(path, "w", encoding="utf-8").write(text.replace("a college ministry", "a campus ministry"))
    assert run(copy, "--check").returncode == 1, "a stale page must fail the check"
    assert run(copy).returncode == 0
    assert run(copy, "--check").returncode == 0
    for p in PAGES:
        assert "a campus ministry" in read(copy, p) and "a college ministry" not in read(copy, p), p


def test_links_fit_each_kind_of_page(copy):
    assert 'href="#dms"' in read(copy, "index.html") and "index.html#dms" not in re.search(r"<header.*?</header>", read(copy, "index.html"), re.S).group(0)
    blog = read(copy, "blog/coming-soon.html")
    assert 'href="../unc.html"' in blog and 'src="../assets/brand/green_icon.png"' in blog and "aria-current" not in re.search(r"<header.*?</header>", blog, re.S).group(0)
    not_found = read(copy, "404.html")
    assert 'href="/unc"' in not_found and 'href="/#dms"' in not_found and 'src="/assets/brand/White_Icon.png"' in not_found
    assert 'href="unc.html"' not in not_found


def test_current_page_is_marked_but_not_the_logo(copy):
    unc = read(copy, "unc.html")
    for block in ("header", "tabbar", "footer"):
        html = re.search(rf'<!-- shared:{block} -->.*?<!-- /shared:{block} -->', unc, re.S).group(0)
        assert 'href="unc.html" aria-current="page"' in html, block
    home = re.search(r"<header.*?</header>", read(copy, "index.html"), re.S).group(0)
    assert 'class="brand" href="index.html" aria-label' in home, "the logo link is not the current page marker"
    assert home.count('aria-current="page"') == 1


def test_a_page_without_markers_is_reported(copy):
    page = os.path.join(copy, "get-connected.html")
    html = open(page, encoding="utf-8").read().replace("<!-- shared:footer -->", "")
    open(page, "w", encoding="utf-8").write(html)
    r = run(copy, "--check")
    assert r.returncode != 0 and "get-connected.html" in r.stderr + r.stdout


def test_new_blog_posts_start_with_the_markers():
    """tools/new_post.py copies the newest post, so the markers have to be in every post."""
    for p in PAGES:
        for name in ("header", "footer", "tabbar", "sheet"):
            assert f"<!-- shared:{name} -->" in read(ROOT, p) and f"<!-- /shared:{name} -->" in read(ROOT, p), (p, name)
