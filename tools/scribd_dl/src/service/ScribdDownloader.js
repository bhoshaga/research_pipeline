import cliProgress from "cli-progress"
import { puppeteerSg } from "../utils/request/PuppeteerSg.js";
import { pdfGenerator } from "../utils/io/PdfGenerator.js";
import { scribdDirectFetcher } from "./ScribdDirectFetcher.js";
import { configLoader } from "../utils/io/ConfigLoader.js";
import { directoryIo } from "../utils/io/DirectoryIo.js"
import * as scribdRegex from "../const/ScribdRegex.js"
import * as scribdFlag  from '../const/ScribdFlag.js'
import { Image } from "../object/Image.js"
import sharp from "sharp";
import path from 'path'
import sanitize from "sanitize-filename";


const output = configLoader.load("DIRECTORY", "output")
const filename = configLoader.load("DIRECTORY", "filename")
const rendertime = parseInt(configLoader.load("SCRIBD", "rendertime"))

class ScribdDownloader {
    constructor() {
        if (!ScribdDownloader.instance) {
            ScribdDownloader.instance = this
        }
        return ScribdDownloader.instance
    }

    async execute(url, flag) {
        let fn;
        if (flag === scribdFlag.IMAGE) {
            console.log(`Mode: IMAGE`)
            fn = this.embeds_image
        } else {
            console.log(`Mode: DEFAULT`)
            fn = this.embeds_default
        }
        if (url.match(scribdRegex.DOCUMENT)) {
            await fn(`https://www.scribd.com/embeds/${scribdRegex.DOCUMENT.exec(url)[2]}/content`)
        } else if (url.match(scribdRegex.EMBED)) {
            await fn(url)
        } else {
            throw new Error(`Unsupported URL: ${url}`)
        }
    }

    async embeds_default(url) {
        const m = scribdRegex.EMBED.exec(url)
        if (m) {
            let id = m[1]

            // navigate to scribd
            let page = await puppeteerSg.getPage(url)

            // wait rendering
            await new Promise(resolve => setTimeout(resolve, 1000))

            // get the title
            let div = await page.$("div.mobile_overlay a")
            let title = decodeURIComponent(await div.evaluate((el) => el.href.split('/').pop().trim()))

            // fast path: fetch the original page images straight from the cdn
            let dir = `${output}/${id}`
            await directoryIo.create(dir)
            let direct = await scribdDirectFetcher.fetch(page, dir)
            if (direct) {
                await pdfGenerator.generate(direct, `${output}/${sanitize(filename == "title" ? title : id)}.pdf`)
                directoryIo.remove(dir)
                await page.close()
                return
            }
            console.log(`direct fetch unavailable, rendering instead`)

            // load all pages
            await page.click('div.document_scroller');
            const container = await page.$('div.document_scroller');
            const height = await container.evaluate(el => el.scrollHeight);
            const clientHeight = await container.evaluate(el => el.clientHeight);
            let cur = await container.evaluate(el => el.scrollTop);
            const bar = new cliProgress.SingleBar({}, cliProgress.Presets.shades_classic);
            bar.start(height, 0);
            while (cur + clientHeight < height) {
                await page.keyboard.press('PageDown');
                await new Promise(resolve => setTimeout(resolve, rendertime))
                cur = await container.evaluate(el => el.scrollTop);
                bar.update(cur + clientHeight);
            }
            bar.stop();

            // remove margin to avoid extra blank page
            let doc_pages = await page.$$("div.outer_page_container div[id^='outer_page_']")
            for (let i = 0; i < doc_pages.length; i++) {
                await page.evaluate((i) => {
                    document.getElementById(`outer_page_${(i + 1)}`).style.margin = 0
                }, i)
            }

            // pdf setting
            let options = {
                path: `${output}/${sanitize(filename == "title" ? title : id)}.pdf`,
                printBackground: true,
                timeout: 0
            }
            let first_page = await page.$("div.outer_page_container div[id^='outer_page_']")
            let style = await first_page.evaluate((el) => el.getAttribute("style"))
            if (style.includes("width:") && style.includes("height:")) {
                options.height = parseInt(style.split("height:")[1].split("px")[0].trim())
                options.width = parseInt(style.split("width:")[1].split("px")[0].trim())
            }

            // show doc only
            await page.evaluate(() => { // eslint-disable-next-line
                document.body.innerHTML = document.querySelector("div.outer_page_container").innerHTML
            })
            
            await directoryIo.create(path.dirname(options.path))
            await page.pdf(options);
            console.log(`Generated: ${options.path}`)

            await page.close()
        } else {
            throw new Error(`Unsupported URL: ${url}`)
        }
    }

    async embeds_image(url) {
        let deviceScaleFactor = 2
        const m = scribdRegex.EMBED.exec(url)
        if (m) {
            let id = m[1]

            // prepare temp dir
            let dir = `${output}/${id}`
            await directoryIo.create(dir)

            // navigate to scribd
            let page = await puppeteerSg.getPage(url)

            // wait rendering
            await new Promise(resolve => setTimeout(resolve, 1000))

            // get the title
            let div = await page.$("div.mobile_overlay a")
            let title = decodeURIComponent(await div.evaluate((el) => el.href.split('/').pop().trim()))

            // fast path: fetch the original page images straight from the cdn
            let direct = await scribdDirectFetcher.fetch(page, dir)
            if (direct) {
                await pdfGenerator.generate(direct, `${output}/${sanitize(filename == "title" ? title : id)}.pdf`)
                directoryIo.remove(dir)
                await page.close()
                return
            }
            console.log(`direct fetch unavailable, rendering instead`)

            // hide blockers
            let doc_container = await page.$("div.document_scroller")
            await doc_container.evaluate((el) => {
                el["style"]["bottom"] = "0px"
                el["style"]["margin-top"] = "0px"
            });
            let doc_toolbar = await page.$("div.toolbar_drop")
            await doc_toolbar.evaluate((el) => el["style"]["display"] = "none");

            // download images
            // handles are re-queried per page and captured rasters are released as we go:
            // keeping every page rendered crashes the renderer on long documents
            let total = (await page.$$("div.outer_page_container div[id^='outer_page_']")).length
            let images = []
            const isTTY = !!process.stdout.isTTY
            const bar = new cliProgress.SingleBar({}, cliProgress.Presets.shades_classic);
            bar.start(total, 0);
            let viewportWidth = 0
            let viewportHeight = 0
            for (let i = 0; i < total; i++) {
                let n = i + 1
                let path = `${dir}/${n.toString().padStart(4, 0)}.png`

                // resume: reuse a valid capture left by a previous interrupted run
                let metadata = await sharp(path).metadata().catch(() => null)
                if (!metadata) {
                    await page.evaluate((n) => { // eslint-disable-next-line
                        document.getElementById(`outer_page_${n}`).scrollIntoView()
                    }, n)

                    // wait until the page image is rendered (image-less pages fall through on timeout)
                    await page.waitForFunction((n) => {
                        const el = document.getElementById(`outer_page_${n}`)
                        const img = el && el.querySelector("img")
                        return !!(img && img.complete && img.naturalWidth > 0)
                    }, { timeout: 8000 }, n).catch(() => {})

                    let doc_page = await page.$(`#outer_page_${n}`)
                    let width = 1191
                    let height = 1684
                    let style = await doc_page.evaluate((el) => el.getAttribute("style"));
                    if (style.includes("width:") && style.includes("height:")) {
                        height = Math.ceil(width * parseInt(style.split("height:")[1].split("px")[0].trim()) / parseInt(style.split("width:")[1].split("px")[0].trim()))
                    }
                    if (width != viewportWidth || height != viewportHeight) {
                        await page.setViewport({ width: width, height: height, deviceScaleFactor: deviceScaleFactor });
                        viewportWidth = width
                        viewportHeight = height
                    }

                    try {
                        await doc_page.screenshot({ path: path });
                    } catch (e) {
                        // one retry with a fresh handle: the viewer can update mid-capture
                        await new Promise(resolve => setTimeout(resolve, 1000))
                        doc_page = await page.$(`#outer_page_${n}`)
                        if (!doc_page) {
                            throw new Error(`page ${n}: ${e.message}`)
                        }
                        await doc_page.screenshot({ path: path });
                    }

                    // release the raster of an already captured page to keep memory bounded
                    if (n - 3 >= 1) {
                        await page.evaluate((n) => { // eslint-disable-next-line
                            document.getElementById(`outer_page_${n}`).querySelectorAll("img").forEach((img) => { img.src = ""; img.remove() })
                        }, n - 3)
                    }

                    metadata = await sharp(path).metadata()
                }
                images.push(new Image(
                    path,
                    metadata.width,
                    metadata.height
                ))
                bar.update(n);
                if (!isTTY && (n % 25 == 0 || n == total)) {
                    console.log(`progress: ${n}/${total}`)
                }
            }
            bar.stop();

            // generate pdf
            await pdfGenerator.generate(images, `${output}/${sanitize(filename == "title" ? title : id)}.pdf`)

            // remove temp dir
            directoryIo.remove(`${dir}`)

            await page.close()
        } else {
            throw new Error(`Unsupported URL: ${url}`)
        }
    }
}

export const scribdDownloader = new ScribdDownloader()
