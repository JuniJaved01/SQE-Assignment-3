// Selenium WebDriver (JavaScript) tests for TaskTracker - Task 4 of SQE Assignment 3.
const { Builder, By, until } = require('selenium-webdriver'); // WebDriver classes
const chrome = require('selenium-webdriver/chrome'); // Chrome-specific options
const fs = require('fs'); // file system for logs and screenshots
const path = require('path'); // build file paths safely

const BASE = process.env.BASE_URL || 'http://127.0.0.1:5000'; // application address
const SHOTS = path.join(__dirname, 'screenshots'); // screenshot folder
const LOG = path.join(__dirname, 'execution-log.txt'); // text log file
fs.mkdirSync(SHOTS, { recursive: true }); // create the screenshot folder
fs.writeFileSync(LOG, ''); // empty the log file at start

function log(msg) { // write one line to console and log file
  const line = `[${new Date().toISOString()}] ${msg}`; // add a timestamp
  console.log(line); // show on screen
  fs.appendFileSync(LOG, line + '\n'); // save to file
}

async function shot(driver, name) { // take a screenshot
  const png = await driver.takeScreenshot(); // base64 PNG from the browser
  fs.writeFileSync(path.join(SHOTS, name + '.png'), png, 'base64'); // save as file
}

function assertEqual(actual, expected, what) { // simple verification helper
  if (actual !== expected) throw new Error(`${what}: expected "${expected}" but got "${actual}"`); // fail test
  log(`  verified ${what}: "${actual}"`); // log success
}

async function waitFor(driver, selector) { // explicit wait for an element
  return driver.wait(until.elementLocated(By.css(selector)), 5000); // wait up to 5 s
}

async function register(driver, user, email, pw) { // fill and submit the register form
  await driver.get(BASE + '/register'); // open register page
  await driver.findElement(By.id('username')).sendKeys(user); // type username
  await driver.findElement(By.id('email')).sendKeys(email); // type email
  await driver.findElement(By.id('password')).sendKeys(pw); // type password
  await driver.findElement(By.id('submit')).click(); // press Register
}

async function login(driver, user, pw) { // fill and submit the login form
  await driver.get(BASE + '/login'); // open login page
  await driver.findElement(By.id('username')).sendKeys(user); // type username
  await driver.findElement(By.id('password')).sendKeys(pw); // type password
  await driver.findElement(By.id('submit')).click(); // press Login
}

const stamp = Date.now() % 100000; // makes usernames unique on every run
const USER = 'sel' + stamp; // test username (6-8 characters)

const tests = [ // the automated test cases
  { id: 'SEL-01 (TC01 positive registration)', run: async (d) => { // valid registration
      await register(d, USER, 'sel@test.com', 'Passw0rdX'); // submit valid data
      await d.wait(until.urlContains('/login'), 5000); // wait for redirect to login
      const msg = await (await waitFor(d, '#success')).getText(); // read success banner
      assertEqual(msg, 'Registered successfully, please log in', 'success banner'); // verify
      await shot(d, 'SEL-01-register-ok'); // screenshot
  } },
  { id: 'SEL-02 (TC03 negative registration, username too short)', run: async (d) => { // invalid registration
      await register(d, 'abc', 'x@test.com', 'Passw0rdX'); // 3-character username
      const msg = await (await waitFor(d, '#error')).getText(); // read the error text
      assertEqual(msg, 'Username must be 4-12 letters or digits', 'error message'); // verify
      assertEqual(await d.getCurrentUrl(), BASE + '/register', 'stays on register page'); // verify URL
      await shot(d, 'SEL-02-register-bad-username'); // screenshot
  } },
  { id: 'SEL-03 (TC12 negative login, wrong password)', run: async (d) => { // wrong password
      await login(d, USER, 'Wrong123X'); // wrong password
      const msg = await (await waitFor(d, '#error')).getText(); // read error
      assertEqual(msg, 'Invalid credentials', 'error message'); // verify
      await shot(d, 'SEL-03-login-wrong-password'); // screenshot
  } },
  { id: 'SEL-04 (TC19 scenario: login, add task, delete task)', run: async (d) => { // mini journey
      await login(d, USER, 'Passw0rdX'); // valid login
      await d.wait(until.urlContains('/tasks'), 5000); // wait for task page
      await d.findElement(By.id('title')).sendKeys('Selenium task'); // type task title
      await d.findElement(By.id('priority')).sendKeys('high'); // choose priority
      await d.findElement(By.id('add')).click(); // press Add
      await d.wait(until.elementLocated(By.css('.task .title')), 5000); // wait for the new row
      const title = await d.findElement(By.css('.task .title')).getText(); // read the row
      assertEqual(title, 'Selenium task', 'task shown in list'); // verify
      await shot(d, 'SEL-04-task-added'); // screenshot
      const oldRow = await d.findElement(By.css('.task')); // remember the row
      await d.findElement(By.css('.task .delete')).click(); // delete the task
      await d.wait(until.stalenessOf(oldRow), 5000); // wait for page reload
      const rows = await d.findElements(By.css('.task')); // count rows
      assertEqual(String(rows.length), '0', 'number of tasks after delete'); // verify
      await shot(d, 'SEL-04-task-deleted'); // screenshot
  } },
];

(async () => { // main runner
  const options = new chrome.Options(); // browser options
  options.addArguments('--headless=new', '--no-sandbox', '--disable-dev-shm-usage', '--window-size=1100,800'); // headless
  if (process.env.CHROME_BIN) options.setChromeBinaryPath(process.env.CHROME_BIN); // optional custom Chrome path
  const driver = await new Builder().forBrowser('chrome').setChromeOptions(options).build(); // start browser
  let passed = 0, failed = 0; // counters
  for (const t of tests) { // run every test
    log(`START ${t.id}`); // log start
    try { await t.run(driver); passed++; log(`PASS  ${t.id}`); } // success
    catch (e) { failed++; log(`FAIL  ${t.id} -> ${e.message}`); await shot(driver, 'FAIL-' + t.id.split(' ')[0]); } // failure
  }
  log(`SUMMARY passed=${passed} failed=${failed}`); // final result
  await driver.quit(); // close browser
  process.exit(failed ? 1 : 0); // exit code for CI
})();
