"""Build the static catalog from the public default branches and Android release."""
import base64
from concurrent.futures import ThreadPoolExecutor
from functools import cache
from html import escape
import io
import json
import mimetypes
import os
from pathlib import Path
import re
import shutil
import sys
from urllib.parse import quote
from urllib.request import Request, urlopen
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
OWNER = "pisanadam"
GITHUB = f"https://github.com/{OWNER}"
API = f"https://api.github.com/repos/{OWNER}"
RAW = f"https://raw.githubusercontent.com/{OWNER}"
WEB_GAMES = [
    ("pota", "POTA", "Spor", "Pota", "android/app/src/main/assets/index.html",
     "Farklı sahalarda, sürükle ve bırak hareketiyle basketbol oyna."),
    ("mini-saha", "Mini Saha", "Spor", "Minisaha", "public/index.html",
     "Hızlı maç ve kariyer modları. Bu HTML sürümü çevrim dışı oynanır."),
    ("ankara-surus", "Ankara Sürüş", "Simülasyon", "ke-i-ren-horizon", "index.html",
     "Ankara sokaklarında 3B serbest sürüş."),
    ("cep-kraft", "CepKraft", "Sandbox", "Mobil-i-in-bedrock-dan-daha-iyi-bir-minecraft", "index.html",
     "Voksel dünyasını keşfet, bloklarla inşa et ve hayatta kal."),
    ("world-xi", "World XI", "Spor", "Minisaha", "world-xi-draft/index.html",
     "Oyuncu seçerek kendi futbol kadronu kur."),
    ("age-of-civilizations", "Age of Civilizations", "Strateji", "Age-of-history-4", "dist/age-of-civilizations.html",
     "Dünya haritasında bir ülke seç ve sıra tabanlı seferini başlat."),
    ("taktik-ops", "Taktik Ops", "Aksiyon", "Csgomobil", "taktik-ops.html",
     "Takımlı turlara dayanan, tarayıcıda oynanan 3B aksiyon oyunu."),
    ("pixel-dunya", "PixelDünya", "Sandbox", "pixel-dunya", "index.html",
     "Piksel haritayı boya, yakınlaştır ve çizimini PNG olarak kaydet."),
    ("jenny-phonk", "Jenny · 3D Phonk Konseri", "Müzik", "miguel-konseri", "index.html",
     "Sanal konser sahnesinde kendi müzik dosyanı çal. İnternet gerekir."),
]


def read(url):
    headers = {"User-Agent": "pisan-oyunlar-pages"}
    token = os.getenv("GH_TOKEN")
    if token and url.startswith(API + "/"):
        headers["Authorization"] = f"Bearer {token}"
    with urlopen(Request(url, headers=headers), timeout=90) as response:
        return response.read()


def api(path):
    return json.loads(read(f"{API}/{path}"))


@cache
def latest_commit(repo):
    return api(f"{repo}/commits/HEAD")["sha"]


def source_file(repo, sha, path):
    return read(f"{RAW}/{repo}/{sha}/{quote(path)}")


def embedded(data, media_type):
    return f"data:{media_type};base64,{base64.b64encode(data).decode('ascii')}"


def package_mini_saha(repo, sha):
    url = f"https://codeload.github.com/{OWNER}/{repo}/zip/{sha}"
    with ZipFile(io.BytesIO(read(url))) as archive:
        prefix = archive.namelist()[0] + "public/"
        document = archive.read(prefix + "index.html").decode("utf-8")

        def resource(path, media_type):
            return embedded(archive.read(prefix + path), media_type)

        document = re.sub(
            r'<script src="(assets/[^"<>]+\.js)"></script>',
            lambda match: f'<script src="{resource(match[1], "text/javascript")}"></script>',
            document,
        )
        for path in sorted(set(re.findall(r'assets/[a-zA-Z0-9_.-]+\.(?:jpg|png|webp)', document))):
            document = document.replace(path, resource(path, mimetypes.guess_type(path)[0]))

        document = re.sub(r'<link\b[^>]*href="(?:manifest\.webmanifest|icons/[^"]+)"[^>]*>', "", document)
        return document.replace("<html", "<html data-minisaha-offline", 1).encode("utf-8")


def package_pixel_dunya(repo, sha, content):
    document = content.decode("utf-8")
    for path, media_type in [("styles.css", "text/css"), ("app.js", "text/javascript"), ("favicon.svg", "image/svg+xml")]:
        target = f'"{path}"'
        if target not in document:
            raise ValueError(f"PixelDünya dosya başvurusu değişti: {path}")
        document = document.replace(target, f'"{embedded(source_file(repo, sha, path), media_type)}"')
    return document.encode("utf-8")


def format_size(size):
    unit = "MB" if size >= 1_000_000 else "KB"
    value = size / (1_000_000 if unit == "MB" else 1_000)
    return f"{value:.1f}".replace(".", ",") + f" {unit}"


def card(title, category, description, format_name, size, download, source, play=None, filename=None, version=None):
    title, category, description, download, source = map(escape, (title, category, description, download, source))
    action_label = f"{format_name.upper()} indir"
    button_style = "secondary" if play else "primary"
    download_attr = f' download="{escape(filename)}"' if filename else ""
    play_link = f'<a class="button primary" href="{escape(play)}" aria-label="{title} oyununu oyna">Oyna</a>' if play else ""
    metadata = f"{format_name.upper()} · {format_size(size)}"
    if version:
        metadata += f" · {escape(version)}"
    return f"""<article class="game" data-format="{format_name}" data-category="{category}">
          <div class="game-meta"><span class="category">{category}</span><span>{metadata}</span></div>
          <h3>{title}</h3>
          <p>{description}</p>
          <div class="actions">
            {play_link}
            <a class="button {button_style}" href="{download}"{download_attr} aria-label="{title} {action_label}">{action_label}</a>
            <a class="source" href="{source}" aria-label="{title} GitHub kaynağı">Kaynak</a>
          </div>
        </article>"""


def build_game(destination, game):
    slug, title, category, repo, path, description = game
    sha = latest_commit(repo)
    content = package_mini_saha(repo, sha) if slug == "mini-saha" else source_file(repo, sha, path)
    if slug == "pixel-dunya":
        content = package_pixel_dunya(repo, sha, content)
    if not re.search(rb"<!doctype html|<html[ >]", content[:8192], re.IGNORECASE):
        raise ValueError(f"HTML dosyası doğrulanamadı: {repo}/{path}")
    location = f"oyna/{slug}/index.html"
    target = destination / location
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)
    print(f"{slug} {sha[:7]} {len(content)}")
    return card(title, category, description, "html", len(content), location,
                f"{GITHUB}/{repo}/blob/{sha}/{quote(path)}", play=location, filename=f"{slug}.html")


def build_android(destination):
    repo = "pisan-relay"
    sha = latest_commit(repo)
    file = "PisanLig.apk"
    package = source_file(repo, sha, file)
    with ZipFile(io.BytesIO(package)) as archive:
        archive.getinfo("AndroidManifest.xml")
        archive.getinfo("classes.dex")
    location = f"indir/{file}"
    (destination / "indir").mkdir()
    (destination / location).write_bytes(package)
    yield card("Pisan Lig", "Oyun istemcisi", "Pisan Lig sunucusuna bağlanan Android istemcisi. Sunucu bağlantısı gerekir.",
               "apk", len(package), location, f"{GITHUB}/{repo}/blob/{sha}/{file}", filename=file)

    repo = "PisanKus-client-"
    release = api(f"{repo}/releases/tags/android")
    if release["prerelease"] or release["draft"]:
        raise ValueError("Kararlı PisanKus Android sürümü bulunamadı")
    assets = {asset["name"]: asset for asset in release["assets"]}
    apk = assets["PisanKusClient-android.apk"]
    version = json.loads(read(assets["android-version.json"]["browser_download_url"]))["versionName"]
    yield card("PisanKus Client", "Oyun başlatıcı", "Minecraft için Android başlatıcı.",
               "apk", apk["size"], apk["browser_download_url"], release["html_url"], version=version)


def main():
    destination = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT / "dist"
    destination.mkdir(parents=True, exist_ok=True)
    shutil.copytree(ROOT / "site" / "assets", destination / "assets", dirs_exist_ok=True)
    with ThreadPoolExecutor(max_workers=5) as executor:
        cards = list(executor.map(lambda game: build_game(destination, game), WEB_GAMES))
    cards.extend(build_android(destination))
    template = (ROOT / "site" / "index.html").read_text()
    (destination / "index.html").write_text(template.replace("<!--CATALOG-->", "\n        ".join(cards)))
    (destination / ".nojekyll").touch()


if __name__ == "__main__":
    main()
