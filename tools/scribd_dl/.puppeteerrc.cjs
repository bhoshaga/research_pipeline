/**
 * Puppeteer 19 defaults to the x86-64 Chromium build on macOS, so on Apple
 * Silicon it runs under Rosetta:
 *
 *   ERROR:chrome_browser_main.cc(1019)] The use of Rosetta to run the x64
 *   version of Chromium on Arm is neither tested nor maintained, and
 *   unexpected behavior will likely result.
 *
 * Besides that warning, a cold Rosetta translation made launches slow enough to
 * blow past Puppeteer's WS-endpoint timeout. This opt-in experiment makes the
 * fetcher download the native Mac_Arm build (~/.cache/puppeteer/chrome/mac_arm-<rev>)
 * instead. Harmless on Intel/Linux — the flag is only read on darwin+arm64.
 *
 * After changing this, re-fetch the browser with:
 *   node node_modules/puppeteer/install.js
 */
module.exports = {
  experiments: {
    macArmChromiumEnabled: true,
  },
};
