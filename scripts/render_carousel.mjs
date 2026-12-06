import { copyFile, mkdir, readdir, readFile, unlink } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { chromium } from "playwright";


const rootDirectory = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const [inputPath = "data/sample_edition.json", outputPath] = process.argv.slice(2);
const inputFile = path.resolve(rootDirectory, inputPath);
const edition = JSON.parse(await readFile(inputFile, "utf8"));
const stories = edition.stories.slice(0, 5);

if (stories.length !== 5) {
  throw new Error("An edition must contain exactly five stories.");
}

const destination = path.resolve(
  rootDirectory,
  outputPath ?? (inputPath.startsWith("output/drafts/") ? path.dirname(inputFile) : path.join("output", "current"))
);

const clearPreviousSlides = async () => {
  await mkdir(destination, { recursive: true });
  const files = await readdir(destination, { withFileTypes: true });
  await Promise.all(
    files
      .filter((file) => file.isFile() && /^(01-cover|0[2-6]-story|07-closing)\.png$/.test(file.name))
      .map((file) => unlink(path.join(destination, file.name)))
  );
};

const escapeHtml = (value) =>
  String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");

const brand = `<div class="brand"><span class="brand-dot"></span>DAILY AI BRIEF</div>`;

const pageShell = (content, accent = "purple") => `<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <style>
    * { box-sizing: border-box; }
    body { margin: 0; background: #080c16; font-family: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; }
    .slide { width: 1080px; height: 1350px; overflow: hidden; position: relative; color: #f8fafc; background: #0a0f1c; padding: 64px; display: flex; flex-direction: column; }
    .slide::before, .slide::after { content: ""; position: absolute; border-radius: 50%; pointer-events: none; filter: blur(4px); }
    .slide::before { width: 680px; height: 680px; top: -420px; right: -290px; background: radial-gradient(circle, var(--accent-soft), transparent 66%); }
    .slide::after { width: 500px; height: 500px; left: -330px; bottom: -310px; background: radial-gradient(circle, rgba(0, 212, 255, .16), transparent 68%); }
    .purple { --accent: #8b82ff; --accent-soft: rgba(108, 99, 255, .40); }
    .cyan { --accent: #00d4ff; --accent-soft: rgba(0, 212, 255, .36); }
    .lime { --accent: #b9f258; --accent-soft: rgba(163, 230, 53, .30); }
    .brand, .eyebrow, .meta, .footer { position: relative; z-index: 1; letter-spacing: .14em; font-size: 22px; font-weight: 700; }
    .brand { display: flex; align-items: center; gap: 14px; }
    .brand-dot { width: 18px; height: 18px; background: var(--accent); border-radius: 6px; box-shadow: 0 0 22px var(--accent); }
    .eyebrow { color: var(--accent); margin-top: 56px; }
    .footer { margin-top: auto; display: flex; justify-content: space-between; color: #a8b0c0; font-size: 20px; letter-spacing: .08em; }
    .cover { justify-content: space-between; }
    .cover-title { position: relative; z-index: 1; margin: 70px 0 0; max-width: 850px; font-size: 110px; line-height: .98; letter-spacing: -.025em; font-weight: 800; }
    .cover-title strong { color: var(--accent); }
    .cover-subtitle { position: relative; z-index: 1; margin-top: 28px; max-width: 640px; color: #b9c2d0; font-size: 32px; line-height: 1.35; }
    .cover-art { position: absolute; right: -82px; bottom: 180px; width: 530px; height: 530px; border: 2px solid rgba(255,255,255,.14); border-radius: 40% 60% 56% 44% / 44% 42% 58% 56%; transform: rotate(-18deg); background: radial-gradient(circle at 30% 30%, rgba(255,255,255,.65) 0 3px, transparent 4px), linear-gradient(135deg, var(--accent-soft), rgba(31,41,55,.2)); box-shadow: inset 0 0 110px rgba(255,255,255,.06), 0 0 90px var(--accent-soft); }
    .cover-art::before, .cover-art::after { content: ""; position: absolute; inset: 75px; border: 2px solid var(--accent); border-radius: inherit; opacity: .62; }
    .cover-art::after { inset: 150px; opacity: .4; }
    .story-list { position: relative; z-index: 1; display: grid; gap: 0; margin-top: 36px; max-width: 760px; }
    .story-list-item { display: flex; gap: 18px; align-items: baseline; color: #e1e6f0; font-size: 23px; line-height: 1.35; padding: 11px 0; border-bottom: 1px solid rgba(255,255,255,.10); }
    .story-list-item span { color: var(--accent); font-weight: 800; flex: none; }
    .story-slide { display: flex; }
    .story-title { position: relative; z-index: 1; margin: 30px 0 0; max-width: 930px; font-size: 62px; line-height: 1.12; letter-spacing: -.025em; overflow-wrap: anywhere; font-weight: 760; }
    .visual { position: relative; z-index: 1; margin: 40px 0 36px; height: 330px; overflow: hidden; border: 1px solid rgba(255,255,255,.16); border-radius: 30px; background: linear-gradient(135deg, #141b2d, #1d2940); box-shadow: inset 0 1px 0 rgba(255,255,255,.08); }
    .story-image { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; opacity: .72; }
    .story-image-overlay { position: absolute; inset: 0; background: linear-gradient(90deg, rgba(10,15,28,.92) 0%, rgba(10,15,28,.42) 58%, rgba(10,15,28,.18) 100%), linear-gradient(0deg, rgba(10,15,28,.78), transparent 62%); }
    .visual::before { content: ""; position: absolute; width: 580px; height: 580px; right: -140px; top: -230px; border-radius: 50%; background: radial-gradient(circle, var(--accent) 0 4%, color-mix(in srgb, var(--accent) 48%, transparent) 24%, transparent 66%); opacity: .9; }
    .visual::after { content: ""; position: absolute; inset: 28px; border: 1px solid rgba(255,255,255,.18); border-radius: 22px; background: linear-gradient(112deg, transparent 12%, rgba(255,255,255,.08) 48%, transparent 76%); }
    .visual-grid { position: absolute; inset: 0; opacity: .42; background-image: linear-gradient(rgba(255,255,255,.10) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,.10) 1px, transparent 1px); background-size: 40px 40px; mask-image: linear-gradient(90deg, black, transparent 88%); }
    .visual-orbit { position: absolute; width: 390px; height: 390px; right: 74px; top: -30px; border: 2px solid color-mix(in srgb, var(--accent) 62%, transparent); border-radius: 50%; box-shadow: 0 0 45px color-mix(in srgb, var(--accent) 28%, transparent); }
    .visual-orbit::before, .visual-orbit::after { content: ""; position: absolute; border-radius: 50%; background: var(--accent); box-shadow: 0 0 24px var(--accent); }
    .visual-orbit::before { width: 18px; height: 18px; left: 38px; top: 54px; }
    .visual-orbit::after { width: 12px; height: 12px; right: 30px; bottom: 66px; }
    .visual-badge { position: absolute; right: 42px; top: 38px; z-index: 1; padding: 11px 16px; border: 1px solid color-mix(in srgb, var(--accent) 62%, transparent); border-radius: 999px; color: var(--accent); background: rgba(10,15,28,.55); font-size: 17px; font-weight: 800; letter-spacing: .12em; }
    .visual-label { position: absolute; left: 42px; bottom: 38px; z-index: 1; max-width: 520px; color: #f8fafc; font-size: 36px; font-weight: 800; line-height: 1; letter-spacing: -.035em; text-shadow: 0 2px 22px rgba(0,0,0,.35); }
    .summary { position: relative; z-index: 1; margin: 54px 0 0; max-width: 900px; color: #e0e6ef; font-size: 38px; line-height: 1.42; }
    .impact { position: relative; z-index: 1; margin-top: 50px; padding: 34px 36px; border-left: 5px solid var(--accent); border-radius: 0 22px 22px 0; background: #182333; }
    .impact-label { color: var(--accent); font-size: 21px; font-weight: 800; letter-spacing: .12em; }
    .impact-copy { margin: 17px 0 0; color: #f5f7fb; font-size: 32px; line-height: 1.38; font-weight: 600; }
    .source { position: relative; z-index: 1; margin-top: 32px; color: #bbc6d8; font-size: 21px; font-weight: 650; letter-spacing: .07em; }
    .closing { justify-content: center; }
    .closing-title { position: relative; z-index: 1; max-width: 900px; margin: 42px 0 0; font-size: 104px; line-height: 1; letter-spacing: -.025em; font-weight: 800; }
    .closing-title strong { color: var(--accent); }
    .closing-copy { position: relative; z-index: 1; max-width: 700px; margin-top: 34px; color: #c3ccd9; font-size: 35px; line-height: 1.28; }
    .follow { position: relative; z-index: 1; display: inline-flex; align-self: flex-start; margin-top: 70px; padding: 22px 30px; border: 2px solid var(--accent); border-radius: 999px; color: var(--accent); font-size: 24px; font-weight: 800; letter-spacing: .08em; }
  </style>
</head>
<body><main class="slide ${accent}">${content}</main></body>
</html>`;

const coverContent = () => `
  ${brand}
  <div class="cover-art"></div>
  <div>
    <div class="eyebrow">${escapeHtml(edition.edition_date)} · YOUR DAILY AI UPDATE</div>
    <h1 class="cover-title">THE DAILY<br><strong>AI BRIEF</strong></h1>
    <p class="cover-subtitle">Five signals shaping what AI can do next.</p>
    <div class="story-list">${stories
      .map(
        (story, index) =>
          `<div class="story-list-item"><span>0${index + 1}</span>${escapeHtml(story.title.length > 65 ? story.title.slice(0, 62).trimEnd() + "…" : story.title)}</div>`
      )
      .join("")}</div>
  </div>
  <div class="footer"><span>${escapeHtml(edition.tagline)}</span><span>SWIPE →</span></div>`;

const storyContent = (story, index) => `
  ${brand}
  <div class="eyebrow">${escapeHtml(story.category)} · 0${index + 2} / 07</div>
  <h1 class="story-title">${escapeHtml(story.title)}</h1>
  <p class="summary">${escapeHtml(story.summary)}</p>
  <section class="impact"><div class="impact-label">WHY IT MATTERS</div><p class="impact-copy">${escapeHtml(story.impact)}</p></section>
  <div class="source">SOURCE: ${escapeHtml(story.source)}</div>
  <div class="footer"><span>${escapeHtml(edition.tagline)}</span><span>0${index + 2} / 07</span></div>`;

const closingContent = () => `
  ${brand}
  <div class="eyebrow">DAILY AI BRIEF</div>
  <h1 class="closing-title">THAT’S YOUR<br><strong>AI BRIEF.</strong></h1>
  <p class="closing-copy">Five stories. A smarter tomorrow. Save this edition and return for the next signal.</p>
  <div class="follow">FOLLOW FOR AI UPDATES →</div>
  <div class="footer"><span>${escapeHtml(edition.tagline)}</span><span>07 / 07</span></div>`;

await clearPreviousSlides();
if (inputFile !== path.join(destination, "edition.json")) {
  await copyFile(inputFile, path.join(destination, "edition.json"));
}
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1080, height: 1350 }, deviceScaleFactor: 1 });

const slides = [
  { filename: "01-cover.png", html: pageShell(coverContent()) },
  ...stories.map((story, index) => ({
    filename: `0${index + 2}-story.png`,
    html: pageShell(storyContent(story, index), story.accent),
  })),
  { filename: "07-closing.png", html: pageShell(closingContent()) },
];

for (const slide of slides) {
  await page.setContent(slide.html, { waitUntil: "load" });
  await page
    .waitForFunction(
      () => Array.from(document.images).every((image) => image.complete),
      { timeout: 15_000 }
    )
    .catch(() => {});
  const overflow = await page.locator(".slide").evaluate((slide) => {
    const footer = slide.querySelector(".footer");
    const footerTop = footer.getBoundingClientRect().top;
    return Array.from(slide.children).some((child) => {
      if (child === footer || getComputedStyle(child).position === "absolute") return false;
      return child.getBoundingClientRect().bottom > footerTop - 16;
    });
  });
  if (overflow) throw new Error(`Content does not fit on ${slide.filename}; shorten the copy.`);
  await page.locator(".slide").screenshot({ path: path.join(destination, slide.filename) });
}

await browser.close();
console.log(`Rendered ${slides.length} slides to ${destination}`);
