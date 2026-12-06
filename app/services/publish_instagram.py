"""Prepare and publish a Daily AI Brief carousel with the Instagram API.

Instagram fetches carousel assets from public HTTPS URLs. This module turns the
locally rendered PNG slides into JPEGs and writes a manifest that a static host
can serve unchanged. Publishing is deliberately opt-in via ``--publish``.
"""

import argparse
import hashlib
import json
import time
from pathlib import Path
from urllib.parse import quote

import httpx
import boto3
from PIL import Image

from app.config import get_settings


SLIDE_NAMES = (
    "01-cover.png",
    "02-story.png",
    "03-story.png",
    "04-story.png",
    "05-story.png",
    "06-story.png",
    "07-closing.png",
)
POLL_INTERVAL_SECONDS = 5
POLL_TIMEOUT_SECONDS = 120


def default_caption(edition: dict[str, object]) -> str:
    categories = [str(story.get("category", "AI")) for story in edition["stories"]]
    return (
        f"Daily AI Brief — {edition['edition_date']}\n\n"
        f"Today’s signals: {', '.join(categories)}.\n\n"
        "Swipe for the context behind the headlines. Save this for later.\n\n"
        "#AI #ArtificialIntelligence #TechNews #MachineLearning"
    )


def prepare_assets(slides_directory: Path) -> tuple[Path, list[Path], str]:
    edition_file = slides_directory / "edition.json"
    if not edition_file.is_file():
        raise ValueError(f"Missing edition data: {edition_file}")
    edition = json.loads(edition_file.read_text())
    if len(edition.get("stories", [])) != 5:
        raise ValueError("The edition must contain exactly five stories.")

    missing = [name for name in SLIDE_NAMES if not (slides_directory / name).is_file()]
    if missing:
        raise ValueError("Missing rendered slides: " + ", ".join(missing))

    assets_directory = slides_directory / "instagram"
    assets_directory.mkdir(exist_ok=True)
    jpeg_files = []
    for slide_name in SLIDE_NAMES:
        source = slides_directory / slide_name
        target = assets_directory / f"{source.stem}.jpg"
        with Image.open(source) as image:
            image.convert("RGB").save(target, "JPEG", quality=92, optimize=True)
        jpeg_files.append(target)

    caption = str(edition.get("caption") or default_caption(edition))
    manifest = {
        "caption": caption,
        "files": [file.name for file in jpeg_files],
        "note": "Host these JPEG files at public HTTPS URLs before running --publish.",
    }
    (assets_directory / "instagram-manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n"
    )
    return assets_directory, jpeg_files, caption


def public_urls(asset_base_url: str, jpeg_files: list[Path]) -> list[str]:
    base = asset_base_url.rstrip("/")
    if not base.startswith("https://"):
        raise ValueError("INSTAGRAM_ASSET_BASE_URL must be a public HTTPS URL.")
    return [f"{base}/{quote(file.name)}" for file in jpeg_files]


def upload_assets(assets_directory: Path, jpeg_files: list[Path]) -> str:
    """Upload prepared images to configured S3-compatible public storage."""
    settings = get_settings()
    if not settings.instagram_s3_bucket or not settings.instagram_asset_base_url:
        raise ValueError(
            "Set INSTAGRAM_S3_BUCKET and INSTAGRAM_ASSET_BASE_URL to upload assets automatically."
        )

    edition_directory = assets_directory.parent.name
    prefix = settings.instagram_s3_prefix.strip("/")
    key_prefix = "/".join(part for part in (prefix, edition_directory, "instagram") if part)
    client = boto3.client(
        "s3",
        region_name=settings.instagram_s3_region,
        endpoint_url=settings.instagram_s3_endpoint_url,
    )
    for file in jpeg_files:
        client.upload_file(
            str(file),
            settings.instagram_s3_bucket,
            f"{key_prefix}/{file.name}",
            ExtraArgs={"ContentType": "image/jpeg", "CacheControl": "public, max-age=31536000, immutable"},
        )
    return f"{settings.instagram_asset_base_url.rstrip('/')}/{edition_directory}/instagram"


def upload_cloudinary(assets_directory: Path, jpeg_files: list[Path]) -> list[str]:
    settings = get_settings()
    if not all((settings.cloudinary_cloud_name, settings.cloudinary_api_key, settings.cloudinary_api_secret)):
        raise ValueError("Set CLOUDINARY_CLOUD_NAME, CLOUDINARY_API_KEY and CLOUDINARY_API_SECRET in .env.")
    urls = []
    with httpx.Client(timeout=60) as client:
        for file in jpeg_files:
            timestamp = str(int(time.time()))
            public_id = f"daily-ai-brief/{assets_directory.parent.name}/{file.stem}"
            signature = hashlib.sha1(
                f"public_id={public_id}&timestamp={timestamp}{settings.cloudinary_api_secret}".encode()
            ).hexdigest()
            with file.open("rb") as image:
                response = client.post(
                    f"https://api.cloudinary.com/v1_1/{settings.cloudinary_cloud_name}/image/upload",
                    data={"api_key": settings.cloudinary_api_key, "timestamp": timestamp,
                          "public_id": public_id, "signature": signature},
                    files={"file": (file.name, image, "image/jpeg")},
                )
            response.raise_for_status()
            url = response.json()["secure_url"]
            if not url.startswith("https://"):
                raise ValueError("Cloudinary returned a non-HTTPS image URL.")
            urls.append(url)
    return urls


def api_request(client: httpx.Client, method: str, url: str, **data: str) -> dict[str, object]:
    request_data = {"params": data} if method.upper() == "GET" else {"data": data}
    response = client.request(method, url, **request_data)
    try:
        response.raise_for_status()
        return response.json()
    except (httpx.HTTPError, ValueError) as error:
        detail = response.text[:500]
        raise RuntimeError(f"Instagram API request failed: {detail}") from error


def wait_until_ready(client: httpx.Client, api_base_url: str, container_id: str, token: str) -> None:
    deadline = time.monotonic() + POLL_TIMEOUT_SECONDS
    while time.monotonic() < deadline:
        result = api_request(
            client, "GET", f"{api_base_url}/{container_id}", access_token=token, fields="status_code"
        )
        status = result.get("status_code")
        if status == "FINISHED":
            return
        if status in {"ERROR", "EXPIRED"}:
            raise RuntimeError(f"Instagram rejected media container {container_id}: {status}")
        time.sleep(POLL_INTERVAL_SECONDS)
    raise RuntimeError(f"Timed out waiting for Instagram media container {container_id}.")


def publish_carousel(image_urls: list[str], caption: str) -> str:
    settings = get_settings()
    if not settings.instagram_access_token or not settings.instagram_user_id:
        raise ValueError("Set INSTAGRAM_ACCESS_TOKEN and INSTAGRAM_USER_ID in .env before publishing.")

    api_base = settings.instagram_graph_api_base_url.rstrip("/")
    media_url = f"{api_base}/{settings.instagram_user_id}/media"
    with httpx.Client(timeout=60) as client:
        children = []
        for image_url in image_urls:
            result = api_request(
                client,
                "POST",
                media_url,
                image_url=image_url,
                is_carousel_item="true",
                access_token=settings.instagram_access_token,
            )
            container_id = str(result["id"])
            wait_until_ready(client, api_base, container_id, settings.instagram_access_token)
            children.append(container_id)

        carousel = api_request(
            client,
            "POST",
            media_url,
            media_type="CAROUSEL",
            children=",".join(children),
            caption=caption,
            access_token=settings.instagram_access_token,
        )
        carousel_id = str(carousel["id"])
        wait_until_ready(client, api_base, carousel_id, settings.instagram_access_token)
        published = api_request(
            client,
            "POST",
            f"{api_base}/{settings.instagram_user_id}/media_publish",
            creation_id=carousel_id,
            access_token=settings.instagram_access_token,
        )
    return str(published["id"])


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepare or publish an Instagram carousel.")
    parser.add_argument("slides_directory", type=Path, help="Edition directory containing edition.json and seven PNG slides.")
    parser.add_argument("--caption", help="Caption to use instead of the generated default.")
    parser.add_argument("--asset-base-url", help="Public HTTPS directory containing the prepared JPEGs.")
    parser.add_argument("--upload", action="store_true", help="Upload JPEGs to configured S3-compatible storage.")
    parser.add_argument("--cloudinary", action="store_true", help="Upload JPEGs to Cloudinary before publishing.")
    parser.add_argument("--publish", action="store_true", help="Publish to Instagram. Omit to prepare assets only.")
    arguments = parser.parse_args()

    assets_directory, jpeg_files, caption = prepare_assets(arguments.slides_directory)
    if arguments.caption:
        caption = arguments.caption
        manifest_file = assets_directory / "instagram-manifest.json"
        manifest = json.loads(manifest_file.read_text())
        manifest["caption"] = caption
        manifest_file.write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"Prepared {len(jpeg_files)} JPEG slides in {assets_directory}")
    print(f"Review caption in {assets_directory / 'instagram-manifest.json'}")

    if not arguments.publish:
        print("Dry run complete. Upload these JPEGs to a public HTTPS folder, then rerun with --publish.")
        return

    settings = get_settings()
    if not settings.instagram_access_token or not settings.instagram_user_id:
        raise ValueError("Set INSTAGRAM_ACCESS_TOKEN and INSTAGRAM_USER_ID in .env before publishing.")
    if arguments.cloudinary:
        if arguments.upload or arguments.asset_base_url:
            raise ValueError("--cloudinary cannot be combined with --upload or --asset-base-url.")
        media_id = publish_carousel(upload_cloudinary(assets_directory, jpeg_files), caption)
        print(f"Published Instagram carousel: {media_id}")
        return
    base_url = arguments.asset_base_url
    if arguments.upload:
        if base_url:
            raise ValueError("Use either --upload or --asset-base-url, not both.")
        base_url = upload_assets(assets_directory, jpeg_files)
        print(f"Uploaded JPEG slides to {base_url}")
    base_url = base_url or settings.instagram_asset_base_url
    if not base_url:
        raise ValueError("Pass --asset-base-url or set INSTAGRAM_ASSET_BASE_URL before publishing.")
    media_id = publish_carousel(public_urls(base_url, jpeg_files), caption)
    print(f"Published Instagram carousel: {media_id}")


if __name__ == "__main__":
    main()
