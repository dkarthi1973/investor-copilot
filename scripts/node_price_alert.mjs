// Node example: push a price alert into the FastAPI webhook (e.g. from a broker websocket or cron).
// node scripts/node_price_alert.mjs PRILI 735.5
const [symbol, price] = process.argv.slice(2);
const res = await fetch("http://localhost:8000/webhooks/price-alert", {
  method: "POST",
  headers: { "Content-Type": "application/json", Authorization: `Bearer ${process.env.WEBHOOK_TOKEN}` },
  body: JSON.stringify({ symbol, price: Number(price), source: "node-script" }),
});
console.log(res.status, await res.json());
