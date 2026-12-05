"""Build the static catalog from the public default branches and Android release."""
import base64
from concurrent.futures import ThreadPoolExecutor
from functools import cache
from html import escape
import io
import json
import mimetypes
from pathlib import Path
import re
import shutil
import subprocess
import sys
from urllib.parse import quote
from urllib.request import Request, urlopen
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
OWNER = "pisanadam"
GITHUB = f"https://github.com/{OWNER}"
RAW = f"https://raw.githubusercontent.com/{OWNER}"
WEB_GAMES = [
    ("yaban", "YABAN", "Hayatta kalma", "-akma-rust", "dist/index.html",
     "Issız adada kaynak topla, alet yap ve kendi üssünü kur."),
    ("tac-cizgisi", "Taç Çizgisi 27", "Spor", "Ta-izgisi", "dist/tac-cizgisi-erkek.html",
     "Bir futbol kulübü seç, kadronu kur ve transferlerle sezona hazırlan."),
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


def request(url, method="GET"):
    return urlopen(
        Request(url, headers={"User-Agent": "pisan-oyunlar-pages"}, method=method),
        timeout=90,
    )


def read(url):
    with request(url) as response:
        return response.read()


@cache
def latest_commit(repo):
    listing = subprocess.check_output(
        ["git", "ls-remote", "--exit-code", f"{GITHUB}/{repo}.git", "HEAD"],
        text=True,
        timeout=60,
    )
    return listing.split()[0]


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


def card(title, category, description, format_name, size, download, source, play=None, filename=None, version=None, apk=None):
    title, category, description, download, source = map(escape, (title, category, description, download, source))
    action_label = f"{format_name.upper()} indir"
    button_style = "secondary" if play else "primary"
    download_attr = f' download="{escape(filename)}"' if filename else ""
    play_link = f'<a class="button primary" href="{escape(play)}" aria-label="{title} oyununu oyna">Oyna</a>' if play else ""
    metadata = f"{format_name.upper()} · {format_size(size)}"
    if version:
        metadata += f" · {escape(version)}"
    apk_link = ""
    apk_attribute = ""
    if apk:
        apk_path, apk_size = apk
        apk_attribute = ' data-android'
        apk_link = (f'<a class="button secondary" href="{escape(apk_path)}" download '
                    f'aria-label="{title} APK indir ({format_size(apk_size)})">APK indir</a>')
    return f"""<article class="game" data-format="{format_name}" data-category="{category}"{apk_attribute}>
          <div class="game-meta"><span class="category">{category}</span><span>{metadata}</span></div>
          <h3>{title}</h3>
          <p>{description}</p>
          <div class="actions">
            {play_link}
            <a class="button {button_style}" href="{download}"{download_attr} aria-label="{title} {action_label}">{action_label}</a>
            {apk_link}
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
    apk = None
    if slug == "yaban":
        package = read(f"{GITHUB}/{repo}/releases/latest/download/YABAN.apk")
        apk = publish_apk(destination, "YABAN.apk", package)
    if slug == "tac-cizgisi":
        package = source_file(repo, sha, "dist/tac-cizgisi.apk")
        apk = publish_apk(destination, "tac-cizgisi.apk", package)
    return card(title, category, description, "html", len(content), location,
                f"{GITHUB}/{repo}/blob/{sha}/{quote(path)}", play=location, filename=f"{slug}.html", apk=apk)


def publish_apk(destination, filename, package):
    with ZipFile(io.BytesIO(package)) as archive:
        archive.getinfo("AndroidManifest.xml")
        archive.getinfo("classes.dex")
    location = f"indir/{filename}"
    (destination / "indir").mkdir(exist_ok=True)
    (destination / location).write_bytes(package)
    return location, len(package)


def build_android(destination):
    repo = "pisan-relay"
    sha = latest_commit(repo)
    file = "PisanLig.apk"
    location, size = publish_apk(destination, file, source_file(repo, sha, file))
    yield card("Pisan Lig", "Oyun istemcisi", "Pisan Lig sunucusuna bağlanan Android istemcisi. Sunucu bağlantısı gerekir.",
               "apk", size, location, f"{GITHUB}/{repo}/blob/{sha}/{file}", filename=file)

    repo = "PisanKus-client-"
    release = f"{GITHUB}/{repo}/releases"
    downloads = f"{release}/download/android"
    apk = f"{downloads}/PisanKusClient-android.apk"
    version = json.loads(read(f"{downloads}/android-version.json"))["versionName"]
    with request(apk, method="HEAD") as response:
        size = int(response.headers["Content-Length"])
    yield card("PisanKus Client", "Oyun başlatıcı", "Minecraft için Android başlatıcı.",
               "apk", size, apk, f"{release}/tag/android", version=version)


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
