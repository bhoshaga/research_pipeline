import puppeteer from 'puppeteer'

class PuppeteerSg {
  constructor() {
    if (!PuppeteerSg.instance) {
      PuppeteerSg.instance = this;
      process.on('exit', () => {
        this.close();
      });
    }
    return PuppeteerSg.instance;
  }

  /**
   * Launch a browser
   */
  async launch() {
    this.browser = await puppeteer.launch({
      headless: "new",
      defaultViewport: null,
      // Puppeteer's 30s default is measured from spawn to the "DevTools listening
      // on ws://" line. A cold Chromium start (first run after the OS purged its
      // caches, Gatekeeper re-scanning the app, or Rosetta translating an x64
      // build) can exceed that and abort the whole download with
      // "Timed out ... while waiting for the WS endpoint URL to appear in stdout".
      // Warm starts take ~3s, so a generous ceiling costs nothing on the happy
      // path while still bounding a genuinely stuck browser.
      timeout: 180000,
    });
  }

  /**
   * New a page
   * @param {string} url 
   * @returns 
   */
  async getPage(url) {
    // memoize the launch so concurrent callers share one browser
    if (!this.launching) {
      this.launching = this.launch().catch((e) => {
        this.launching = null
        throw e
      })
    }
    await this.launching
    let page = await this.browser.newPage()
    await page.goto(url, {
      waitUntil: "load",
    })
    return page
  }

  /**
   * Close the browser
   */
  async close() {
    if (this.browser) {
      await this.browser.close();
      this.browser = null;
      this.launching = null;
    }
  }
}

export const puppeteerSg = new PuppeteerSg()
