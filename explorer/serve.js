import {createServer} from "node:http";
import {readFile} from "node:fs/promises";

const files = new Map([
  ["/", ["index.html", "text/html"]],
  ["/app.js", ["app.js", "text/javascript"]],
  ["/model.js", ["model.js", "text/javascript"]],
  ["/sample.json", ["sample.json", "application/json"]],
  ["/style.css", ["style.css", "text/css"]],
  ["/vue.js", ["node_modules/vue/dist/vue.esm-browser.prod.js", "text/javascript"]],
]);

// Restrict serving to static application files. The process never reads an
// imported trace and has no route for sending data to the server.
const server = createServer(async (req, res) => {
  const item = files.get(req.url);
  if (!item || req.method !== "GET") {
    res.writeHead(404);
    return res.end();
  }
  try {
    const data = await readFile(new URL(item[0], import.meta.url));
    res.writeHead(200, {
      "Content-Type": item[1] + "; charset=utf-8",
      "X-Content-Type-Options": "nosniff",
      "Cache-Control": "no-store",
      "Referrer-Policy": "no-referrer",
    });
    res.end(data);
  } catch {
    res.writeHead(500);
    res.end("Missing application files. Run npm ci in explorer.");
  }
});
server.listen(Number(process.env.PORT ?? 4292), "127.0.0.1", () => {
  console.log("Trace explorer running at http://127.0.0.1:" + server.address().port);
});
