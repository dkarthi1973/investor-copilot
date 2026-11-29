# Investor Copilot: the use case in one page

*For readers with no technical background.*

## The problem
An investor with shares in one place (ICICI Direct) and mutual funds in another (Zerodha Coin) has no single
view of the money. The holdings sit in separate statements. It is hard to answer simple questions:

- How much am I really up or down, in total?
- Am I too dependent on one sector?
- Which of my 100+ small share positions are quietly losing money?
- Do I own several mutual funds that all do the same thing?

## What Investor Copilot does
It reads your holdings file, adds publicly available company and fund data, checks everything against a
written rule-book, and tells you in plain language **what deserves a second look**.

| Step | What happens | You do |
|---|---|---|
| 1. Load | Your share and mutual-fund holdings are combined into one picture, called a snapshot | Drop in your holdings workbook |
| 2. Enrich | Company ratios (price vs. earnings, return on capital, debt, profit growth) come from Screener.in. Fund returns come from official fund NAV history | Nothing |
| 3. Check | The rule-book flags concerns, such as a share down by half or too many funds | Nothing |
| 4. Read | A dashboard and a written report show the flags, ordered by importance | Read and decide |

## What you get
- **One total:** invested amount, current value, overall gain or loss.
- **Sector view:** how your shares are spread across sectors. Click a sector to see its stocks and each one's PE
  (the price you pay for each rupee of yearly profit). A sector row shows the median PE of its stocks.
- **Flags ranked HIGH, MEDIUM or LOW:**
  - HIGH: for example, a share that has lost about half its value or more.
  - MEDIUM: for example, too many mutual funds, or two funds that hold the same kind of thing.
  - LOW: for example, a big winner that may now take up more of the portfolio than you meant it to.
- **A score out of 100 per share:** a quick read on business quality, from returns, profit growth, debt, valuation
  and promoter holding. "WEAK" means the numbers deserve a closer look, not "sell".
- **A monthly report:** the same findings written up as a document.

## An example of how it helps
A share is down 50%. On its own, that is only a loss. Copilot shows what sits behind it:

- *Business still healthy, price fell:* healthy returns, low debt, profits growing. You may decide to keep holding.
- *Business weakening:* profits shrinking while the price is still high. This deserves a harder look.

The question moves from "it is down, should I panic?" to "has the business changed since I bought it?"

## What it will not do
- **It does not trade.** It cannot buy or sell anything. There is no connection to your broker.
- **It does not give tips or tell you what to buy.** Every suggestion is worded as "evaluate this", with the reason
  and the rule behind it.
- **It does not do your tax.** For tax filing, ask a chartered accountant.
- **It cannot show returns over time, or short-term vs. long-term gains.** Your holdings file has no purchase
  dates. Adding a trade history would unlock that.
- **It does not read news or price charts.** The share score uses company ratios only.

## Where the numbers come from, and why you can trust them
- Every figure is calculated by the program, never guessed by the AI. The AI only explains the results.
- If a number is missing, the tool says "not available" instead of filling in a guess.
- The limits behind each flag (for example, "ten funds or fewer" or "no single sector above 40% of your shares") sit in one settings file
  you can read and change.
- Your holdings file is only read, never changed. Your data stays on your computer. Company and fund data is
  fetched from public sources.

## Your role
Copilot narrows hundreds of data points to a short list of things to look at. **You make the decisions.**
For decisions that matter, consult a SEBI-registered adviser.

*Educational analysis, not investment advice.*
