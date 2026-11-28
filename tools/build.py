#!/usr/bin/env python3
"""Keeps the shared parts of every page (header, footer, mobile tab bar, Pull up sheet) in sync.

The one copy of each lives in partials/. Every page wraps its copy in markers:

    <!-- shared:header -->
    ...generated, do not edit here...
    <!-- /shared:header -->

Run from the repo root:
    python3 tools/build.py          rewrites the marked blocks in every page from partials/
    python3 tools/build.py --check  changes nothing; exits 1 if any page is out of date (CI runs this)

For each page the script adjusts the links: blog posts get ../ in front, 404.html gets absolute
paths, the home page links to #dms in place, and the link to the page you are on gets aria-current.
The pages are still plain HTML that Vercel serves as they are; this script only writes the repeated parts.
Python 3 standard library only.
"""
import os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BLOCKS = ["header", "footer", "tabbar", "sheet"]
ATTR = re.compile(r'\b(href|src)="([^"]*)"')


def pages():
    out = sorted(f for f in os.listdir(ROOT) if f.endswith(".html"))
    blog = os.path.join(ROOT, "blog")
    if os.path.isdir(blog):
        out += sorted("blog/" + f for f in os.listdir(blog) if f.endswith(".html"))
    return out


def partial(name):
    with open(os.path.join(ROOT, "partials", name + ".html"), encoding="utf-8") as f:
        return f.read().rstrip("\n")


def is_local(value):
    return bool(value) and not value.startswith(("#", "/", "mailto:", "tel:", "data:", "javascript:")) and "://" not in value


def render(name, page):
    html = partial(name)
    mine = os.path.basename(page)

    def fix_link(m):
        attr, value = m.groups()
        if not is_local(value):
            return m.group(0)
        if page.startswith("blog/"):
            return f'{attr}="../{value}"'
        if page == "404.html":  # can be served at any URL, so it needs absolute paths
            path, _, frag = value.partition("#")
            if path == "index.html":
                path = "/"
            elif path.endswith(".html"):
                path = "/" + path[:-5]
            else:
                path = "/" + path
            return f'{attr}="{path}{"#" + frag if frag else ""}"'
        if page == "index.html" and value.startswith("index.html#"):
            return f'{attr}="{value[len("index.html"):]}"'
        return m.group(0)

    def mark_current(m):  # the link to this very page
        tag = m.group(0)
        if "brand" in tag or page.startswith("blog/") or page == "404.html":
            return tag
        return tag.replace(f'href="{mine}"', f'href="{mine}" aria-current="page"', 1) if f'href="{mine}"' in tag else tag

    html = re.sub(r"<a [^>]*>", mark_current, html)
    return ATTR.sub(fix_link, html)


def build(page, text):
    for name in BLOCKS:
        pat = re.compile(rf"(<!-- shared:{name} -->\n).*?(\n<!-- /shared:{name} -->)", re.S)
        if len(pat.findall(text)) != 1:
            raise SystemExit(f"ERROR: {page} needs exactly one <!-- shared:{name} --> ... <!-- /shared:{name} --> block")
        body = render(name, page)
        text = pat.sub(lambda m: m.group(1) + body + m.group(2), text)
    return text


def main():
    check = "--check" in sys.argv[1:]
    stale = []
    for page in pages():
        path = os.path.join(ROOT, page)
        with open(path, encoding="utf-8") as f:
            old = f.read()
        new = build(page, old)
        if new != old:
            stale.append(page)
            if not check:
                with open(path, "w", encoding="utf-8") as f:
                    f.write(new)
    if check and stale:
        print("These pages are out of date with partials/: " + ", ".join(stale))
        print("Run: python3 tools/build.py   (then commit the result)")
        return 1
    print(("All pages match partials/." if check else f"Updated {len(stale)} page(s).") if not (check and stale) else "")
    return 0


if __name__ == "__main__":
    sys.exit(main())
