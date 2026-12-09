import axios from "axios"
import fs from "fs/promises"
import sharp from "sharp"
import cliProgress from "cli-progress"
import { Image } from "../object/Image.js"

const CONCURRENCY = 16
const RETRIES = 2
const TIMEOUT = 20000
const CONTENT_URL_RE = /^https?:\/\/[^/]+\/(.+)\/pages\/(.+)\.jsonp$/

class ScribdDirectFetcher {
    constructor() {
        if (!ScribdDirectFetcher.instance) {
            ScribdDirectFetcher.instance = this
        }
        return ScribdDirectFetcher.instance
    }

    /**
     * Try to download the original page images straight from the CDN.
     * Much faster than rendering: no scrolling, no screenshots, original quality.
     * @param {object} page puppeteer page with the embed loaded
     * @param {string} dir temp dir to store the images
     * @returns {Promise<Image[]|null>} ordered images, or null when unavailable
     */
    async fetch(page, dir) {
        // page manifest from the viewer (keyed 1..N); the first pages are inlined
        // in the initial html and expose an img src instead of a contentUrl
        await page.waitForFunction(() => {
            const dm = window.docManager
            const src = dm && (dm.allPages || dm.pages)
            return src && Object.keys(src).length > 0
        }, { timeout: 8000 }).catch(() => {})
        let manifest = await this.readManifest(page)
        if (!manifest || manifest.length === 0) {
            return null
        }

        // inlined pages only get their img when scrolled near; resolve the few of them
        let missing = manifest.filter((e) => !e.contentUrl && !e.imgSrc)
        if (missing.length > 0 && missing.length <= 10) {
            for (const e of missing) {
                await page.evaluate((n) => { // eslint-disable-next-line
                    document.getElementById(`outer_page_${n}`).scrollIntoView()
                }, e.n)
                await page.waitForFunction((n) => {
                    const el = document.getElementById(`outer_page_${n}`)
                    const img = el && el.querySelector("img")
                    return !!(img && img.src)
                }, { timeout: 5000 }, e.n).catch(() => {})
            }
            manifest = await this.readManifest(page)
        }
        manifest.sort((a, b) => a.n - b.n)
        if (manifest.some((e) => !e.contentUrl && !e.imgSrc)) {
            return null
        }

        // the jsonp name maps to the original raster: /pages/<name>.jsonp -> /images/<name>.jpg
        // html.scribd.com serves the least compressed variant (the jsonp's declared orig)
        const sample = manifest.find((e) => e.contentUrl)
        if (!sample) {
            return null
        }
        const assetsHost = new URL(sample.contentUrl).host
        let host = null
        for (const candidate of ["html.scribd.com", assetsHost]) {
            const mid = manifest[Math.floor(manifest.length / 2)]
            const probes = [sample, mid.contentUrl ? mid : sample]
            const ok = (await Promise.all(probes.map((e) =>
                this.download(this.imageUrl(e, candidate))
                    .then((b) => this.isJpeg(b))
                    .catch(() => false)
            ))).every(Boolean)
            if (ok) {
                host = candidate
                break
            }
        }
        if (!host) {
            return null
        }

        // pool download
        const isTTY = !!process.stdout.isTTY
        const bar = new cliProgress.SingleBar({}, cliProgress.Presets.shades_classic)
        bar.start(manifest.length, 0)
        let done = 0
        let next = 0
        let failed = null
        const images = new Array(manifest.length)
        const worker = async () => {
            while (next < manifest.length && !failed) {
                const i = next++
                const entry = manifest[i]
                try {
                    const path = `${dir}/${entry.n.toString().padStart(4, 0)}.jpg`
                    // resume: reuse a valid image left by a previous interrupted run
                    let buffer = await fs.readFile(path).catch(() => null)
                    if (!buffer || !this.isJpeg(buffer)) {
                        for (let attempt = 0; ; attempt++) {
                            try {
                                buffer = await this.download(this.imageUrl(entry, host))
                                break
                            } catch (e) {
                                if (attempt >= RETRIES) throw e
                                await new Promise((resolve) => setTimeout(resolve, 500 * (attempt + 1) + Math.random() * 150))
                            }
                        }
                        if (!this.isJpeg(buffer)) {
                            throw new Error(`page ${entry.n}: not a jpeg`)
                        }
                        await fs.writeFile(path, buffer)
                    }
                    const metadata = await sharp(buffer).metadata()
                    images[i] = new Image(path, metadata.width, metadata.height)
                    done++
                    bar.update(done)
                    if (!isTTY && (done % 50 == 0 || done == manifest.length)) {
                        console.log(`progress: ${done}/${manifest.length}`)
                    }
                } catch (e) {
                    failed = e
                }
            }
        }
        await Promise.all(Array.from({ length: Math.min(CONCURRENCY, manifest.length) }, worker))
        bar.stop()
        if (failed) {
            console.log(`direct fetch failed (${failed.message}), falling back to rendering`)
            return null
        }
        return images
    }

    /**
     * Read the per-page manifest from the viewer
     * @param {object} page puppeteer page
     * @returns {Promise<object[]|null>}
     */
    async readManifest(page) {
        return await page.evaluate(() => {
            const dm = window.docManager
            const src = dm && (dm.allPages || dm.pages)
            if (!src) return null
            const entries = []
            for (const k of Object.keys(src)) {
                const p = src[k]
                if (!p) continue
                const img = p.containerElem ? p.containerElem.querySelector("img") : null
                entries.push({
                    n: parseInt(k),
                    contentUrl: p.contentUrl || null,
                    imgSrc: img && img.src ? img.src : null,
                })
            }
            return entries
        })
    }

    /**
     * Resolve the original image url for a manifest entry
     * @param {object} entry
     * @param {string} host
     * @returns {string}
     */
    imageUrl(entry, host) {
        if (entry.contentUrl) {
            const m = CONTENT_URL_RE.exec(entry.contentUrl)
            if (m) {
                return `https://${host}/${m[1]}/images/${m[2]}.jpg`
            }
        }
        return entry.imgSrc
    }

    /**
     * Fetch a url as a buffer
     * @param {string} url
     * @returns {Promise<Buffer>}
     */
    async download(url) {
        const response = await axios.get(url, {
            responseType: "arraybuffer",
            timeout: TIMEOUT,
            headers: { Referer: "https://www.scribd.com/" },
        })
        return Buffer.from(response.data)
    }

    /**
     * @param {Buffer} buffer
     * @returns {boolean}
     */
    isJpeg(buffer) {
        return buffer && buffer.length > 2 && buffer[0] === 0xff && buffer[1] === 0xd8
    }
}

export const scribdDirectFetcher = new ScribdDirectFetcher()
