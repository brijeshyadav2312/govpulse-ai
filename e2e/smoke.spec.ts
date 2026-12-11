import AxeBuilder from '@axe-core/playwright';
import { expect, test } from '@playwright/test';

test.beforeEach(async ({ page }) => {
  await page.goto('/');
  await page.evaluate(() => localStorage.clear());
  await page.reload();
});

test('onboarding, matching, filters, saving and accessibility', async ({ page }) => {
  // ---- Step 1: name validation then a valid name
  await expect(page.getByRole('heading', { name: 'What should we call you?' })).toBeVisible();
  await page.getByRole('button', { name: 'Continue to category' }).click();
  await expect(page.getByText('Please enter your name.')).toBeVisible();
  await page.getByLabel('Full name').fill('E2E User');
  await page.getByRole('button', { name: 'Continue to category' }).click();

  // ---- Step 2: DOB + category relaxation readout
  await expect(page.getByRole('heading', { name: /Date of birth & category/ })).toBeVisible();
  const dob = page.locator('#f-dob');
  await dob.fill('31021998'); // 31 Feb does not exist
  await expect(page.getByText(/That date does not exist/)).toBeVisible();
  await dob.fill('15061998'); // typed digits are auto-formatted
  await expect(dob).toHaveValue('15/06/1998');
  await expect(page.getByText(/Age today: \d+ years/)).toBeVisible();
  // The calendar icon is a native date input and syncs the text field.
  const calendar = page.getByLabel('Choose date of birth from the calendar');
  await expect(calendar).toBeAttached();
  await calendar.fill('1990-03-05');
  await expect(dob).toHaveValue('05/03/1990');
  await dob.fill('15061998');
  await page.getByRole('radio', { name: /OBC/ }).check();
  await expect(page.getByText(/\+3 yr OBC relaxation/)).toBeVisible();
  await page.getByRole('button', { name: 'Continue to qualification' }).click();

  // ---- Step 3: degree, branch and GATE toggle
  await expect(page.getByRole('heading', { name: 'Highest qualification' })).toBeVisible();
  await page.getByRole('radio', { name: 'B.Tech / B.E.' }).check();
  await page.getByRole('radio', { name: 'IT / Computer Science' }).check();
  const gate = page.getByRole('checkbox', { name: /valid GATE score/ });
  await gate.check();
  await expect(gate).toBeChecked();
  await page.getByRole('button', { name: 'Continue to experience' }).click();

  // ---- Step 4: experience and competitive-exam toggle
  await expect(page.getByRole('heading', { name: /Experience & preferred sectors/ })).toBeVisible();
  await page.getByRole('radio', { name: 'Fresher' }).check();
  const competitive = page.getByRole('checkbox', { name: /national competitive exams/ });
  await competitive.uncheck();
  await expect(competitive).not.toBeChecked();
  await competitive.check();
  await page.getByRole('button', { name: 'Continue to states' }).click();

  // ---- Step 5: state search + multi-select
  await expect(page.getByRole('heading', { name: 'Preferred states' })).toBeVisible();
  const stateSearch = page.getByRole('textbox', { name: /Search states or union territories/ });
  await stateSearch.fill('uttar');
  await expect(page.locator('.chip-opt', { hasText: 'Uttarakhand' })).toBeVisible();
  await page.locator('.chip-opt', { hasText: 'Uttar Pradesh' }).click();
  await expect(page.getByText(/Selected: 1 \(Uttar Pradesh\)/)).toBeVisible();
  await page.getByRole('button', { name: 'Clear state search' }).click();
  await page.getByRole('button', { name: 'See my matches' }).click();

  // ---- Matches view (the header is intentionally hidden on small screens)
  const scopeChips = page.locator('#matches-filters .chip--scope');
  await expect(scopeChips.first()).toBeVisible();
  await expect(scopeChips.first()).toContainText('Eligible');

  // search with no results, then reset
  const search = page.locator('#feed-search');
  await search.fill('zzzz');
  await expect(page.getByText(/No notice matches/)).toBeVisible();
  await page.getByRole('button', { name: 'Show all notices' }).click();
  await expect(search).toHaveValue('');

  // sector filter (if the profile has any card in that sector)
  const sectorChips = page.locator('#matches-filters .chip:not(.chip--scope)');
  if ((await sectorChips.count()) > 1) {
    const chip = sectorChips.nth(1);
    const chipText = (await chip.innerText()).split('\n')[0].trim();
    await chip.click();
    await expect(chip).toHaveAttribute('aria-pressed', 'true');
    const meta = await page
      .locator('.cards .card .card__orgmeta')
      .evaluateAll((els) => els.map((el) => (el.textContent || '').trim()));
    expect(meta.length).toBeGreaterThan(0);
    meta.forEach((text) => expect(text.startsWith(chipText)).toBeTruthy());
    await chip.click();
  }

  // sort control: accessible name follows the visible selection
  await page.locator('#feed-sort').click();
  await page.getByRole('option', { name: 'Closing soon' }).click();
  await expect(page.locator('#feed-sort')).toHaveAttribute('aria-label', /Closing soon/);

  // not-eligible scope
  await scopeChips.nth(1).click();
  await expect(scopeChips.nth(1)).toHaveAttribute('aria-pressed', 'true');
  await expect(page.locator('#matches-list')).toBeVisible();
  await scopeChips.first().click();

  // save the first notice and verify persistence
  const firstCard = page.locator('.cards .card').first();
  const savedTitle = (await firstCard.locator('.card__title').innerText()).trim();
  await firstCard.getByRole('button', { name: /^Save this notice/ }).click();
  const savedNav = page.getByRole('button', { name: /^Saved/ }).last();
  await expect(savedNav).toContainText('1');
  await savedNav.click();
  await expect(page.getByRole('heading', { name: savedTitle }).first()).toBeVisible();

  // details sheet: open, focused dialog, Escape closes and restores focus
  const details = page.getByRole('button', { name: 'Details' }).first();
  await details.click();
  const sheet = page.locator('dialog#sheet');
  await expect(sheet).toBeVisible();
  await expect(sheet).toHaveAttribute('aria-modal', 'true');
  await page.keyboard.press('Escape');
  await expect(sheet).toBeHidden();

  // saved notices survive a reload (localStorage)
  await page.reload();
  await page.getByRole('button', { name: /^Saved/ }).last().click();
  await expect(page.getByRole('heading', { name: savedTitle }).first()).toBeVisible();

  // ---- Responsive sanity: no horizontal overflow
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth > document.documentElement.clientWidth,
  );
  expect(overflow).toBe(false);

  // ---- Accessibility: axe must find no violations on the main views
  for (const nav of [/^Matches/, /^Saved/, /^Profile/]) {
    await page.getByRole('button', { name: nav }).last().click();
    const results = await new AxeBuilder({ page }).analyze();
    expect(
      results.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target).join(', ')}`),
    ).toEqual([]);
  }

  // ---- Same scan in dark theme (contrast tokens differ)
  await page.getByRole('button', { name: /theme/i }).first().click();
  await page.getByRole('button', { name: /^Matches/ }).last().click();
  const darkResults = await new AxeBuilder({ page }).analyze();
  expect(
    darkResults.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target).join(', ')}`),
  ).toEqual([]);
});
