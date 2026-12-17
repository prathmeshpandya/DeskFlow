// End-to-end tests: each one is something a real user does, in a real browser.
// They rely on the demo data from seed_demo (reset by global-setup.ts before every run).
import { expect, test, type Page } from "@playwright/test";

const PASSWORD = process.env.DESKFLOW_DEMO_PASSWORD ?? "deskflow-demo";

async function logIn(page: Page, username: string) {
  await page.goto("/login");
  await page.getByLabel("Username").fill(username);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/tickets$/);
}

const column = (page: Page, name: string) => page.getByRole("region", { name });
const card = (page: Page, title: string) => page.getByRole("link", { name: new RegExp(title) });

test("visitors must log in, and a wrong password is refused", async ({ page }) => {
  await page.goto("/tickets");
  await expect(page).toHaveURL(/\/login\?next=%2Ftickets/);

  await page.getByLabel("Username").fill("acme-alice");
  await page.getByLabel("Password").fill("wrong-password");
  await page.getByRole("button", { name: "Sign in" }).click();
  // (Not getByRole("alert"): Next.js has its own hidden alert region that announces page changes.)
  await expect(page.getByText("Wrong username or password.")).toBeVisible();
});

test("a requester sees only their own tickets and can't drag them", async ({ page }) => {
  await logIn(page, "acme-alice");
  await expect(page.getByText("acme-alice · requester")).toBeVisible();

  await expect(card(page, "VPN disconnects")).toBeVisible();   // Alice's
  await expect(card(page, "Printer on 3rd floor")).toHaveCount(0); // Bob's
  // A plain link for requesters: no drag hints for screen readers.
  await expect(card(page, "VPN disconnects")).not.toHaveAttribute("aria-roledescription", /.+/);
  await expect(page.getByText("Only IT staff can move tickets")).toBeVisible();
});

test("an agent drags a card to another column and it stays there", async ({ page }) => {
  await logIn(page, "acme-agent-1");
  const printer = card(page, "Printer on 3rd floor");
  await expect(column(page, "Open").getByText("Printer on 3rd floor")).toBeVisible();

  // Drag with small mouse steps, like a person: dnd-kit only starts a drag after some movement.
  const from = await printer.boundingBox();
  const to = await column(page, "In progress").boundingBox();
  if (!from || !to) throw new Error("board not on screen");
  await page.mouse.move(from.x + from.width / 2, from.y + from.height / 2);
  await page.mouse.down();
  await page.mouse.move(to.x + to.width / 2, to.y + 60, { steps: 15 });
  await page.mouse.up();

  await expect(column(page, "In progress").getByText("Printer on 3rd floor")).toBeVisible();
  await page.reload(); // saved in Django, not just moved on screen
  await expect(column(page, "In progress").getByText("Printer on 3rd floor")).toBeVisible();
});

test("an internal note is visible to agents but never to the requester", async ({ browser }) => {
  const note = `Internal check ${Date.now()}`;

  const agent = await browser.newPage();
  await logIn(agent, "acme-agent-1");
  await agent.goto("/tickets/1");
  await agent.getByPlaceholder("Write a reply…").fill(note);
  await agent.getByLabel("Internal note (only IT staff see it)").check();
  await agent.getByRole("button", { name: "Post reply" }).click();
  await expect(agent.getByText(note)).toBeVisible();

  const requester = await browser.newPage(); // a separate browser session (own cookies)
  await logIn(requester, "acme-alice");
  await requester.goto("/tickets/1");
  await expect(requester.getByText("Thanks, I'm looking into it.")).toBeVisible(); // public reply
  await expect(requester.getByText(note)).toHaveCount(0);
});

test("a requester opens a ticket and lands on it with SLA deadlines", async ({ page }) => {
  await logIn(page, "acme-bob");
  await page.getByRole("link", { name: "New ticket" }).first().click();
  await expect(page).toHaveURL(/\/tickets\/new$/);
  // Next.js keeps the previous page (the board, with its own Priority filter) mounted but hidden,
  // so Back is instant. Look only inside the new-ticket form.
  const form = page.locator("form").filter({ has: page.getByRole("button", { name: "Create ticket" }) });
  await form.getByLabel("Title").fill("Keyboard missing the Q key");
  await form.getByLabel("Priority").selectOption("high");
  await form.getByRole("button", { name: "Create ticket" }).click();

  await expect(page).toHaveURL(/\/tickets\/\d+$/);
  await expect(page.getByRole("heading", { name: "Keyboard missing the Q key" })).toBeVisible();
  await expect(page.getByText("On track").first()).toBeVisible();
});

test("another company's ticket is simply not found", async ({ page }) => {
  await logIn(page, "globex-agent-1"); // Globex has tickets #1-#3; Acme has #5
  await page.goto("/tickets/5");
  await expect(page.getByRole("heading", { name: "Ticket not found" })).toBeVisible();
});
