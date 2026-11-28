const { chromium } = require('@playwright/test');
(async () => {
    const browser = await chromium.launch();
    const page = await browser.newPage();
    page.on('console', m => { if (m.type() === 'error') console.log('CONSOLE:', m.text().slice(0, 200)); });
    page.on('response', async r => {
        if (r.url().includes('/portrait/')) console.log('API', r.status(), r.url().replace('http://localhost:3000', ''));
    });
    await page.goto('http://localhost:3000/login');
    await page.locator('#username').fill('student_3');
    await page.locator('#password').fill('aag81_4ZKVhyEVc8x0CvAIbz');
    await page.locator('button[type="submit"]').click();
    await page.waitForTimeout(4000);
    console.log('URL:', page.url());
    const err = await page.locator('.login-error').textContent().catch(() => '(no error shown)');
    console.log('FORM ERROR:', err);
    await browser.close();
})();
