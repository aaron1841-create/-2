"""HTTP server and web interface for the URL shortener."""

import argparse
import html
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import quote, urlsplit

from shortener import Shortener


MAX_REQUEST_BODY = 1_000_000


class URLShortenerHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, server_address, shortener):
        self.shortener = shortener
        super().__init__(server_address, ShortenerRequestHandler)


class ShortenerRequestHandler(BaseHTTPRequestHandler):
    def _send_response(self, status, content_type, body, headers=()):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        for name, value in headers:
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def _send_json_error(self, status, message):
        body = (
            '{"error":' + json.dumps(message, ensure_ascii=False) + "}"
        ).encode("utf-8")
        self._send_response(status, "application/json; charset=utf-8", body)

    def _read_url_from_json(self):
        content_type = self.headers.get("Content-Type", "")
        if content_type.partition(";")[0].strip().lower() != "application/json":
            raise ValueError("JSON 본문이 필요합니다")

        content_length = self.headers.get("Content-Length")
        if content_length is None:
            raise ValueError("요청 본문 길이가 없습니다")
        try:
            body_length = int(content_length)
        except ValueError as error:
            raise ValueError("요청 본문 길이가 올바르지 않습니다") from error
        if body_length < 0 or body_length > MAX_REQUEST_BODY:
            raise ValueError("요청 본문 크기가 올바르지 않습니다")

        body = self.rfile.read(body_length)
        if len(body) != body_length:
            raise ValueError("요청 본문이 잘렸습니다")

        payload = json.loads(body.decode("utf-8"), object_pairs_hook=tuple)
        if not isinstance(payload, tuple) or len(payload) != 1:
            raise ValueError("JSON 본문은 url 항목 하나를 포함해야 합니다")
        entry = payload[0]
        if (
            not isinstance(entry, tuple)
            or len(entry) != 2
            or entry[0] != "url"
            or not isinstance(entry[1], str)
        ):
            raise ValueError("url은 문자열이어야 합니다")
        return entry[1]

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/":
            self._send_homepage()
            return
        if path == "/table":
            self._send_table_page()
            return

        code = path[1:] if path.startswith("/") else ""
        if not code or "/" in code:
            self._send_json_error(404, "단축 코드를 찾을 수 없습니다")
            return
        try:
            url = self.server.shortener.expand(code)
        except ValueError:
            self._send_json_error(404, "단축 코드를 찾을 수 없습니다")
            return

        location = quote(url, safe=":/?#[]@!$&'()*+,;=%")
        self._send_response(
            302,
            "text/plain; charset=utf-8",
            b"",
            (("Location", location),),
        )

    def do_POST(self):
        if urlsplit(self.path).path != "/shorten":
            self._send_json_error(404, "요청 경로를 찾을 수 없습니다")
            return

        try:
            url = self._read_url_from_json()
            code = self.server.shortener.shorten(url)
        except ValueError:
            self._send_json_error(400, "잘못된 JSON 또는 URL입니다")
            return

        body = (
            '{"code":' + json.dumps(code, ensure_ascii=True) + "}"
        ).encode("utf-8")
        self._send_response(200, "application/json; charset=utf-8", body)

    def _send_homepage(self):
        page = """<!doctype html>
<html lang="ko">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>링크를 짧게</title>
  <style>
    :root { color-scheme: light; font-family: Inter, ui-sans-serif, system-ui, sans-serif;
      color: #172033; background: #f3f6fb; }
    * { box-sizing: border-box; }
    body { margin: 0; min-height: 100vh; display: grid; place-items: center;
      padding: 32px 18px; }
    main { width: min(100%, 700px); }
    .topline { color: #4263eb; font-size: .82rem; font-weight: 750;
      letter-spacing: .12em; text-transform: uppercase; }
    h1 { margin: 12px 0 8px; font-size: clamp(2.2rem, 7vw, 3.8rem);
      letter-spacing: -.055em; line-height: 1.05; }
    .intro { color: #667085; font-size: 1.08rem; line-height: 1.6; }
    .card { margin-top: 30px; padding: clamp(20px, 5vw, 34px);
      border: 1px solid #e4e9f2; border-radius: 22px; background: white;
      box-shadow: 0 22px 65px #263b6514; }
    label { display: block; margin-bottom: 10px; font-weight: 700; }
    .url-row { display: flex; gap: 10px; }
    input { min-width: 0; flex: 1; padding: 14px 15px; border: 1px solid #d6dce8;
      border-radius: 11px; font: inherit; outline: none; }
    input:focus { border-color: #4263eb; box-shadow: 0 0 0 3px #4263eb20; }
    button { border: 0; border-radius: 11px; padding: 0 20px; color: white;
      background: #3158d8; font: inherit; font-weight: 700; cursor: pointer; }
    button:hover { background: #2448bd; }
    .hint { margin: 11px 0 0; color: #7a8497; font-size: .9rem; }
    #shorten-result { min-height: 24px; margin-top: 20px; overflow-wrap: anywhere; }
    #shorten-result a { display: inline-block; margin-top: 8px; color: #2448bd;
      font-weight: 700; }
    .footer { margin-top: 22px; color: #7a8497; font-size: .9rem; }
    .footer a { color: #4263eb; font-weight: 650; text-decoration: none; }
    @media (max-width: 560px) {
      .url-row { flex-direction: column; }
      button { min-height: 48px; }
    }
  </style>
</head>
<body>
  <main>
    <div class="topline">Simple URL shortener</div>
    <h1>긴 링크를<br>짧고 간편하게</h1>
    <p class="intro">URL을 입력하면 바로 사용할 수 있는 짧은 링크를 만들어 드립니다.</p>
    <section class="card">
      <form id="shorten-form" action="/shorten" method="post">
        <label for="url-input">단축할 URL</label>
        <div class="url-row">
          <input id="url-input" name="url" type="url" placeholder="https://example.com/your-long-link"
            autocomplete="url" required>
          <button type="submit">짧은 링크 만들기</button>
        </div>
        <p class="hint">HTTP 또는 HTTPS 링크를 입력해 주세요.</p>
      </form>
      <div id="shorten-result" aria-live="polite"></div>
    </section>
    <p class="footer">저장된 해시 테이블 보기: <a href="/table">충돌 시각화</a></p>
  </main>
  <script>
    const form = document.querySelector("#shorten-form");
    const input = document.querySelector("#url-input");
    const result = document.querySelector("#shorten-result");
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      result.textContent = "링크를 만드는 중입니다…";
      try {
        const response = await fetch("/shorten", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ url: input.value })
        });
        const payload = await response.json();
        if (!response.ok) {
          throw new Error(payload.error || "URL을 처리하지 못했습니다.");
        }
        const link = document.createElement("a");
        link.href = `/${encodeURIComponent(payload.code)}`;
        link.textContent = `${location.origin}${link.pathname}`;
        result.replaceChildren(document.createTextNode("완료! 단축 링크:"), link);
      } catch (error) {
        result.textContent = error.message;
      }
    });
  </script>
</body>
</html>
"""
        self._send_response(
            200,
            "text/html; charset=utf-8",
            page.encode("utf-8"),
        )

    def _send_table_page(self):
        table = self.server.shortener._url_to_code
        buckets = [[] for _ in range(table.capacity)]
        for url, code in table.items():
            buckets[table.bucket_index(url)].append((url, code))

        bucket_sections = []
        for bucket_index, chain in enumerate(buckets):
            collision_class = " has-collision" if len(chain) > 1 else ""
            bucket_sections.append(
                f'<section class="bucket{collision_class}" '
                f'data-bucket-index="{bucket_index}" '
                f'data-chain-length="{len(chain)}">'
                f'<div class="bucket-heading"><h2>버킷 {bucket_index}</h2>'
                f'<span>{len(chain)}개 항목</span></div>'
            )
            if not chain:
                bucket_sections.append(
                    '<p class="empty-chain">비어 있는 체인</p></section>'
                )
                continue

            bucket_sections.append('<ol class="chain">')
            for chain_position, (url, code) in enumerate(chain, 1):
                trace = table.hash_trace(url)
                final_hash = table.bucket_index(url)
                escaped_url = html.escape(url, quote=True)
                escaped_code = html.escape(code, quote=True)
                collision_label = (
                    "충돌 발생" if len(chain) > 1 else "충돌 없음"
                )
                bucket_sections.append(
                    '<li class="chain-node">'
                    '<div class="node-heading">'
                    f'<span class="node-position">체인 노드 {chain_position}</span>'
                    f'<span class="collision-label">{collision_label}</span>'
                    '</div>'
                    '<p class="url-value"><span>원래 URL</span>'
                    f'<code>{escaped_url}</code></p>'
                    '<p class="short-code"><span>단축 코드</span>'
                    f'<code>{escaped_code}</code></p>'
                    '<div class="hash-facts">'
                    f'<span>호너 해시값: <strong>{final_hash}</strong></span>'
                    f'<span>실제 저장 위치: <strong>버킷 {bucket_index}, '
                    f'체인 노드 {chain_position}/{len(chain)}</strong></span>'
                    '</div>'
                    '<details><summary>문자별 호너 계산 과정</summary>'
                    '<ol class="trace">'
                )
                previous = 0
                for character_index, (character, value) in enumerate(
                    zip(url, trace), 1
                ):
                    codepoint = ord(character)
                    escaped_character = html.escape(character)
                    bucket_sections.append(
                        f'<li><span>{character_index}.</span> '
                        f'<code>{escaped_character}</code> '
                        f'(U+{codepoint:04X}): '
                        f'(31 × {previous} + {codepoint}) % '
                        f'{table.capacity} = {value}</li>'
                    )
                    previous = value
                bucket_sections.append("</ol></details></li>")
            bucket_sections.append("</ol></section>")

        page = f"""<!doctype html>
<html lang="ko">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>해시 테이블 시각화</title>
  <style>
    :root {{ color-scheme: light; font-family: Inter, ui-sans-serif, system-ui, sans-serif;
      color: #172033; background: #f3f6fb; }}
    * {{ box-sizing: border-box; }}
    body {{ margin: 0; padding: 30px 18px 60px; }}
    main {{ width: min(100%, 1100px); margin: 0 auto; }}
    a {{ color: #3158d8; font-weight: 650; text-decoration: none; }}
    .back {{ display: inline-block; margin-bottom: 24px; }}
    .eyebrow {{ color: #4263eb; font-size: .8rem; font-weight: 750;
      letter-spacing: .12em; text-transform: uppercase; }}
    h1 {{ margin: 8px 0; font-size: clamp(2rem, 5vw, 3rem); letter-spacing: -.04em; }}
    .intro {{ max-width: 760px; color: #667085; line-height: 1.6; }}
    .summary {{ display: flex; flex-wrap: wrap; gap: 10px; margin: 22px 0; }}
    .summary span {{ padding: 8px 12px; border: 1px solid #e1e7f0;
      border-radius: 999px; background: white; color: #536078; font-size: .9rem; }}
    .bucket-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(320px, 1fr));
      gap: 14px; align-items: start; }}
    .bucket {{ overflow: hidden; border: 1px solid #e0e6f0; border-radius: 16px;
      background: white; box-shadow: 0 8px 24px #263b650a; }}
    .bucket.has-collision {{ border-color: #f0ad5e; box-shadow: 0 0 0 2px #f0ad5e30; }}
    .bucket-heading {{ display: flex; align-items: center; justify-content: space-between;
      padding: 14px 16px; border-bottom: 1px solid #edf0f5; background: #fafbfe; }}
    .has-collision .bucket-heading {{ background: #fff8ed; }}
    h2 {{ margin: 0; font-size: 1rem; }}
    .bucket-heading span {{ color: #7a8497; font-size: .82rem; }}
    .empty-chain {{ margin: 0; padding: 22px 16px; color: #9aa3b2; font-size: .9rem; }}
    .chain {{ display: grid; gap: 12px; margin: 0; padding: 14px; list-style: none; }}
    .chain-node {{ min-width: 0; padding: 14px; border: 1px solid #e7ebf2;
      border-radius: 12px; background: white; }}
    .has-collision .chain-node {{ border-color: #f3d9b5; }}
    .node-heading, .hash-facts {{ display: flex; flex-wrap: wrap; justify-content: space-between;
      gap: 8px; }}
    .node-position, .collision-label {{ font-size: .78rem; font-weight: 700; }}
    .node-position {{ color: #667085; }}
    .collision-label {{ color: #a64b00; }}
    .url-value, .short-code {{ display: grid; gap: 5px; margin: 13px 0; }}
    .url-value span, .short-code span {{ color: #7a8497; font-size: .75rem; }}
    code {{ overflow-wrap: anywhere; font-family: ui-monospace, SFMono-Regular, monospace;
      font-size: .83rem; }}
    .hash-facts {{ justify-content: flex-start; margin: 12px 0; color: #536078;
      font-size: .8rem; }}
    .hash-facts strong {{ color: #172033; }}
    details {{ margin-top: 12px; border-top: 1px solid #edf0f5; padding-top: 10px; }}
    summary {{ color: #3158d8; font-size: .84rem; font-weight: 700; cursor: pointer; }}
    .trace {{ display: grid; gap: 5px; max-height: 300px; overflow: auto;
      margin: 10px 0 0; padding-left: 26px; color: #596579; font-size: .76rem; }}
    .trace li {{ overflow-wrap: anywhere; }}
  </style>
</head>
<body>
  <main>
    <a class="back" href="/">← URL 단축기로 돌아가기</a>
    <div class="eyebrow">Live data structure</div>
    <h1>해시 테이블 시각화</h1>
    <p class="intro">각 버킷은 실제 URL→코드 해시 테이블에서 다시 구성했습니다.
      호너 계산의 중간값, 최종 해시값, 버킷 위치와 체인 순서를 확인할 수 있습니다.
      항목이 둘 이상인 버킷은 충돌로 강조됩니다.</p>
    <div class="summary">
      <span>버킷 수: {table.capacity}</span>
      <span>저장된 URL: {table.size}</span>
      <span>적재율: {table.load_factor:.3f}</span>
    </div>
    <div class="bucket-grid">
      {''.join(bucket_sections)}
    </div>
  </main>
</body>
</html>
"""
        self._send_response(
            200,
            "text/html; charset=utf-8",
            page.encode("utf-8"),
        )


def create_server(host="0.0.0.0", port=8000, shortener=None):
    active_shortener = shortener if shortener is not None else Shortener()
    return URLShortenerHTTPServer((host, port), active_shortener)


def main():
    parser = argparse.ArgumentParser(description="Run the URL shortener website.")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    server = create_server(args.host, args.port)
    print(f"URL shortener listening on http://{args.host}:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping URL shortener.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
