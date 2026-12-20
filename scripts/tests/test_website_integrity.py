"""Offline checks for retroSCP's factual static website and legal documents."""
import hashlib
from html.parser import HTMLParser
from pathlib import Path
import re
import struct
import subprocess
import tempfile
import unittest
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[2]
SITE = ROOT / "docs/web"


class Document(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.ids, self.links, self.images = [], [], []
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            self.ids.append(attrs["id"])
        if tag == "a" and "href" in attrs:
            self.links.append(attrs["href"])
        if tag in {"img", "script", "link"}:
            source = attrs.get("src") or attrs.get("href")
            if source:
                self.links.append(source)
        if tag == "img":
            self.images.append(attrs)


class WebsiteIntegrityTests(unittest.TestCase):
    def test_pages_entry_resolves_to_the_site_from_the_docs_root(self):
        entry = ROOT / "docs/index.html"
        document = Document(entry.read_text())
        self.assertTrue(document.links)
        for link in document.links:
            target = (entry.parent / link).resolve()
            if target.is_dir():
                target /= "index.html"
            self.assertEqual(target, SITE / "index.html")
            self.assertTrue(target.is_file())
        self.assertTrue((entry.parent / ".nojekyll").is_file())

    def test_legacy_privacy_url_redirects_to_existing_page(self):
        entry = ROOT / "docs/privacy.html"
        content = entry.read_text()
        self.assertIn('<meta http-equiv="refresh" content="0; url=web/privacy.html">', content)
        self.assertIn("web/privacy.html", Document(content).links)
        self.assertTrue((SITE / "privacy.html").is_file())

    def test_support_is_reachable_without_a_redirect_or_github_account(self):
        addresses = set()
        for page in [ROOT / "docs/support.html", SITE / "support.html", SITE / "privacy.html"]:
            content = page.read_text()
            self.assertIn("retroSCP", content)
            self.assertNotIn('http-equiv="refresh"', content)
            links = Document(content).links
            contacts = [link for link in links if link.startswith("mailto:")]
            self.assertTrue(contacts)
            for contact in contacts:
                address = urlsplit(contact).path
                self.assertIn(f">{address}</a>", content)
                addresses.add(address)
        self.assertEqual(len(addresses), 1)
        self.assertIn("web/support.html", Document((ROOT / "docs/support.html").read_text()).links)

    def test_generated_public_documents_are_current(self):
        result = subprocess.run(["python3", str(ROOT / "scripts/prepare-website"), "--check"],
                                capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((SITE / "LICENCE.md").read_bytes(), (ROOT / "LICENSE").read_bytes())

    def test_canonical_application_licence_preserves_the_gpl_text(self):
        licence = (ROOT / "LICENSE").read_text()
        self.assertIn("SPDX-License-Identifier: GPL-3.0-or-later", (ROOT / "licenses/retroSCP-NOTICE.txt").read_text())
        body = licence
        self.assertIn("GNU GENERAL PUBLIC LICENSE", body)
        self.assertIn("17. Interpretation of Sections 15 and 16.", body)
        # SHA-256 of https://www.gnu.org/licenses/gpl-3.0.txt, retrieved verbatim.
        self.assertEqual(hashlib.sha256(body.encode()).hexdigest(),
                         "3972dc9744f6499f0f9b2dbf76696f2ae7ad8af9b23dde66d6af86c9dfb36986")

    def test_every_local_link_and_fragment_resolves_inside_the_static_site(self):
        for page in SITE.glob("*.html"):
            document = Document(page.read_text())
            self.assertEqual(len(document.ids), len(set(document.ids)), page.name)
            for link in document.links:
                with self.subTest(page=page.name, link=link):
                    url = urlsplit(link)
                    if url.scheme == "mailto":
                        self.assertIn(page.name, {"support.html", "privacy.html"})
                        self.assertRegex(link, r"^mailto:[a-zA-Z0-9._+-]+@[a-zA-Z0-9.-]+[.][a-zA-Z]+$")
                        continue
                    if url.scheme or url.netloc:
                        self.assertEqual(url.scheme, "https")
                        continue
                    target = (page.parent / unquote(url.path)).resolve() if url.path else page
                    self.assertTrue(target.is_relative_to(SITE), "Link escapes website root")
                    self.assertTrue(target.is_file(), target)
                    if url.fragment and target.suffix == ".html":
                        self.assertIn(unquote(url.fragment), Document(target.read_text()).ids)
            for image in document.images:
                self.assertIn("alt", image)

    def test_latest_release_links_are_stable_and_screenshots_are_valid(self):
        index = (SITE / "index.html").read_text()
        readme = (ROOT / "README.md").read_text()
        self.assertNotIn("data-version", index)
        self.assertIn("https://github.com/retrotools-apps/retroSCP/releases/latest",
                      Document(index).links)
        self.assertIn("https://github.com/retrotools-apps/retroSCP/releases", Document(index).links)
        self.assertIn("https://github.com/retrotools-apps/retroSCP/releases/latest", readme)
        frozen_release = re.compile(r"(?:retroSCP-|Version\s+)\d+\.\d+\.\d+")
        self.assertNotRegex(index, frozen_release)
        self.assertNotRegex(readme, frozen_release)
        screenshots = [image for image in Document(index).images if image["src"].endswith(".webp")]
        self.assertTrue(screenshots)
        for image in screenshots:
            content = (SITE / image["src"]).read_bytes()
            self.assertEqual(content[:4], b"RIFF")
            self.assertEqual(content[8:12], b"WEBP")

    def test_product_screenshots_have_the_accepted_opaque_mac_size(self):
        directory = ROOT / "docs/product/screenshots"
        expected = {
            "01-workspace.png", "02-connections.png", "03-new-connection.png",
            "04-tunnels.png", "05-binary-viewer.png",
        }
        self.assertEqual({path.name for path in directory.glob("*.png")}, expected)
        for path in directory.glob("*.png"):
            content = path.read_bytes()
            self.assertEqual(content[:8], b"\x89PNG\r\n\x1a\n", path.name)
            self.assertEqual(struct.unpack(">II", content[16:24]), (1440, 900), path.name)
            self.assertNotIn(content[25], {4, 6}, path.name)

    def test_animations_are_optional_and_no_runtime_network_client_is_added(self):
        script = (SITE / "script.js").read_text()
        self.assertIn("document.querySelector('#year')", script)
        self.assertIn("IntersectionObserver", script)
        self.assertIn("prefers-reduced-motion: reduce", script)
        self.assertNotRegex(script, r"\b(?:fetch|XMLHttpRequest|WebSocket)\s*\(")
        self.assertIn("@media(prefers-reduced-motion:reduce)", (SITE / "retroscp.css").read_text())

    def test_guide_navigation_has_its_own_visibility_rule(self):
        guide = (SITE / "guide.html").read_text()
        self.assertIn('class="wrap guide-main"', guide)
        self.assertIn('class="guide-nav"', guide)
        self.assertRegex((SITE / "retroscp.css").read_text(),
                         r"\.guide-main\s+\.guide-nav\s+a\s*\{[^}]*display:\s*inline")

    def test_privacy_and_support_are_public_and_exported(self):
        self.assertTrue((SITE / "privacy.html").is_file())
        self.assertTrue((SITE / "support.html").is_file())
        for page in ["index.html", "guide.html", "changelog.html", "license.html", "notices.html"]:
            self.assertIn("privacy.html", Document((SITE / page).read_text()).links)
            self.assertIn("support.html", Document((SITE / page).read_text()).links)

    def test_deployment_export_contains_public_assets_but_not_local_notes(self):
        with tempfile.TemporaryDirectory(prefix="retroscp-site-export-") as directory:
            output = Path(directory) / "site"
            result = subprocess.run(["python3", str(ROOT / "scripts/prepare-website"), "--output", str(output)],
                                    capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue((output / "index.html").is_file())
            self.assertTrue((output / "privacy.html").is_file())
            self.assertTrue((output / "support.html").is_file())
            self.assertFalse((output / "README.txt").exists())
            self.assertFalse(list(output.rglob(".DS_Store")))
            for page in output.glob("*.html"):
                for link in Document(page.read_text()).links:
                    url = urlsplit(link)
                    if not url.scheme and url.path:
                        self.assertTrue((page.parent / unquote(url.path)).is_file())

    def test_deployment_export_does_not_overwrite_an_existing_directory(self):
        with tempfile.TemporaryDirectory(prefix="retroscp-site-existing-") as directory:
            sentinel = Path(directory) / "keep.txt"
            sentinel.write_text("existing content")
            result = subprocess.run(["python3", str(ROOT / "scripts/prepare-website"), "--output", directory],
                                    capture_output=True, text=True, timeout=10)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(sentinel.read_text(), "existing content")


if __name__ == "__main__":
    unittest.main()
