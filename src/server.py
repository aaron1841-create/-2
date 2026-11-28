"""HTTP server and web interface for the URL shortener."""

import argparse
import html
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qsl, quote, urlsplit

from linear_probing_hash_table import LinearProbingHashTable
from shortener import Shortener


MAX_REQUEST_BODY = 1_000_000


class URLShortenerHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, server_address, shortener):
        self.shortener = shortener
        self.linear_probing_shortener = Shortener(strategy="linear_probing")
        super().__init__(server_address, ShortenerRequestHandler)

    def get_shortener(self, strategy):
        if strategy == "chaining":
            return self.shortener
        if strategy == "linear_probing":
            return self.linear_probing_shortener
        raise ValueError("알 수 없는 해시 테이블 방식입니다")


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

    def _read_url_and_strategy_from_json(self):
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
        if not isinstance(payload, tuple):
            raise ValueError("JSON 본문은 객체여야 합니다")

        url = None
        has_url = False
        strategy = "chaining"
        has_strategy = False
        for entry in payload:
            if not isinstance(entry, tuple) or len(entry) != 2:
                raise ValueError("JSON 항목 형식이 올바르지 않습니다")
            name, value = entry
            if name == "url" and not has_url and isinstance(value, str):
                url = value
                has_url = True
            elif (
                name == "strategy"
                and not has_strategy
                and isinstance(value, str)
            ):
                strategy = value
                has_strategy = True
            else:
                raise ValueError("JSON은 url과 선택적 strategy만 포함할 수 있습니다")

        if not has_url:
            raise ValueError("url은 문자열이어야 합니다")
        return url, strategy

    @staticmethod
    def _strategy_from_query(query):
        strategy = "chaining"
        has_strategy = False
        for name, value in parse_qsl(query, keep_blank_values=True):
            if name != "strategy":
                continue
            if has_strategy:
                raise ValueError("strategy는 한 번만 지정할 수 있습니다")
            strategy = value
            has_strategy = True
        return strategy

    def do_GET(self):
        request = urlsplit(self.path)
        path = request.path
        try:
            strategy = self._strategy_from_query(request.query)
            shortener = self.server.get_shortener(strategy)
        except ValueError:
            self._send_json_error(404, "해시 테이블 방식을 찾을 수 없습니다")
            return

        if path == "/":
            self._send_homepage(strategy)
            return
        if path == "/table":
            self._send_table_page(strategy)
            return

        code = path[1:] if path.startswith("/") else ""
        if not code or "/" in code:
            self._send_json_error(404, "단축 코드를 찾을 수 없습니다")
            return
        try:
            url = shortener.expand(code)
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
            url, strategy = self._read_url_and_strategy_from_json()
            shortener = self.server.get_shortener(strategy)
            code = shortener.shorten(url)
        except ValueError:
            self._send_json_error(400, "잘못된 JSON 또는 URL입니다")
            return

        body = (
            '{"code":' + json.dumps(code, ensure_ascii=True) + "}"
        ).encode("utf-8")
        self._send_response(200, "application/json; charset=utf-8", body)

    def _send_homepage(self, strategy):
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
    select { width: 100%; margin-bottom: 16px; padding: 12px 13px;
      border: 1px solid #d6dce8; border-radius: 11px; background: white; font: inherit; }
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
        <label for="strategy-input">해시 충돌 처리 방식</label>
        <select id="strategy-input" name="strategy">
          <option value="chaining"__CHAINING_SELECTED__>개별 체이닝</option>
          <option value="linear_probing"__LINEAR_SELECTED__>선형 탐지</option>
        </select>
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
    <p class="footer">저장된 해시 테이블 보기:
      <a id="table-link" href="/table?strategy=__SELECTED_STRATEGY__">충돌 시각화</a></p>
  </main>
  <script>
    const form = document.querySelector("#shorten-form");
    const input = document.querySelector("#url-input");
    const strategyInput = document.querySelector("#strategy-input");
    const tableLink = document.querySelector("#table-link");
    const result = document.querySelector("#shorten-result");
    strategyInput.addEventListener("change", () => {
      tableLink.href = `/table?strategy=${encodeURIComponent(strategyInput.value)}`;
    });
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      result.textContent = "링크를 만드는 중입니다…";
      try {
        const response = await fetch("/shorten", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ url: input.value, strategy: strategyInput.value })
        });
        const payload = await response.json();
        if (!response.ok) {
          throw new Error(payload.error || "URL을 처리하지 못했습니다.");
        }
        const link = document.createElement("a");
        link.href = `/${encodeURIComponent(payload.code)}?strategy=${encodeURIComponent(strategyInput.value)}`;
        link.textContent = `${location.origin}${link.pathname}${link.search}`;
        result.replaceChildren(document.createTextNode("완료! 단축 링크:"), link);
      } catch (error) {
        result.textContent = error.message;
      }
    });
  </script>
</body>
</html>
"""
        page = page.replace(
            "__CHAINING_SELECTED__",
            " selected" if strategy == "chaining" else "",
        )
        page = page.replace(
            "__LINEAR_SELECTED__",
            " selected" if strategy == "linear_probing" else "",
        )
        page = page.replace("__SELECTED_STRATEGY__", strategy)
        self._send_response(
            200,
            "text/html; charset=utf-8",
            page.encode("utf-8"),
        )

    @staticmethod
    def _append_horner_trace(fragments, table, url):
        fragments.append(
            '<details><summary>문자별 호너 계산 과정</summary><ol class="trace">'
        )
        previous = 0
        for character_index, (character, value) in enumerate(
            zip(url, table.hash_trace(url)), 1
        ):
            codepoint = ord(character)
            escaped_character = html.escape(character)
            fragments.append(
                f'<li><span>{character_index}.</span> '
                f'<code>{escaped_character}</code> '
                f'(U+{codepoint:04X}): '
                f'(31 × {previous} + {codepoint}) % '
                f'{table.capacity} = {value}</li>'
            )
            previous = value
        fragments.append("</ol></details>")

    def _render_chaining_buckets(self, table):
        buckets = [[] for _ in range(table.capacity)]
        for url, code in table.items():
            buckets[table.bucket_index(url)].append((url, code))

        fragments = []
        for bucket_index, chain in enumerate(buckets):
            collision_class = " has-collision" if len(chain) > 1 else ""
            fragments.append(
                f'<section class="bucket{collision_class}" '
                f'data-bucket-index="{bucket_index}" '
                f'data-chain-length="{len(chain)}" '
                f'data-collision="{str(len(chain) > 1).lower()}">'
                f'<div class="bucket-heading"><h2>버킷 {bucket_index}</h2>'
                f'<span>{len(chain)}개 항목</span></div>'
            )
            if not chain:
                fragments.append(
                    '<p class="empty-chain">비어 있는 체인</p></section>'
                )
                continue

            fragments.append('<ol class="chain">')
            for chain_position, (url, code) in enumerate(chain, 1):
                original_hash = table.bucket_index(url)
                escaped_url = html.escape(url, quote=True)
                escaped_code = html.escape(code, quote=True)
                collision_label = (
                    "충돌 발생" if len(chain) > 1 else "충돌 없음"
                )
                fragments.append(
                    f'<li class="chain-node" '
                    f'data-original-hash="{original_hash}" '
                    f'data-collision="{str(len(chain) > 1).lower()}">'
                    '<div class="node-heading">'
                    f'<span class="node-position">체인 노드 {chain_position}</span>'
                    f'<span class="collision-label">{collision_label}</span>'
                    '</div>'
                    '<p class="url-value"><span>원래 URL</span>'
                    f'<code>{escaped_url}</code></p>'
                    '<p class="short-code"><span>단축 코드</span>'
                    f'<code>{escaped_code}</code></p>'
                    '<div class="hash-facts">'
                    f'<span>호너 해시값: <strong>{original_hash}</strong></span>'
                    f'<span>실제 저장 위치: <strong>버킷 {bucket_index}, '
                    f'체인 노드 {chain_position}/{len(chain)}</strong></span>'
                    '</div>'
                )
                self._append_horner_trace(fragments, table, url)
                fragments.append("</li>")
            fragments.append("</ol></section>")
        return fragments

    def _render_linear_probing_buckets(self, table):
        fragments = []
        for slot_index, entry in enumerate(table._buckets):
            if entry is None:
                fragments.append(
                    f'<section class="bucket" data-bucket-index="{slot_index}" '
                    f'data-slot-index="{slot_index}" data-chain-length="0" '
                    'data-collision="false">'
                    f'<div class="bucket-heading"><h2>버킷 {slot_index}</h2>'
                    '<span>빈 슬롯</span></div>'
                    '<p class="empty-chain">비어 있는 슬롯</p></section>'
                )
                continue

            url, code = entry
            original_hash = table.bucket_index(url)
            probe_path = []
            probe_index = original_hash
            for _ in range(table.capacity):
                probe_path.append(probe_index)
                if probe_index == slot_index:
                    break
                probe_index = (probe_index + 1) % table.capacity
            else:
                raise RuntimeError("저장 슬롯까지의 탐지 경로를 계산할 수 없습니다")

            collided = len(probe_path) > 1
            collision_class = " has-collision" if collided else ""
            collision_value = str(collided).lower()
            collision_label = "충돌 발생" if collided else "충돌 없음"
            escaped_url = html.escape(url, quote=True)
            escaped_code = html.escape(code, quote=True)
            path_text = " → ".join(str(index) for index in probe_path)
            fragments.append(
                f'<section class="bucket{collision_class}" '
                f'data-bucket-index="{slot_index}" '
                f'data-slot-index="{slot_index}" '
                'data-chain-length="1" '
                f'data-original-hash="{original_hash}" '
                f'data-collision="{collision_value}">'
                f'<div class="bucket-heading"><h2>버킷 {slot_index}</h2>'
                '<span>저장 항목 1개</span></div>'
                '<ol class="chain">'
                f'<li class="chain-node" data-slot-index="{slot_index}" '
                f'data-original-hash="{original_hash}" '
                f'data-collision="{collision_value}">'
                '<div class="node-heading">'
                f'<span class="node-position">저장 슬롯 {slot_index}</span>'
                f'<span class="collision-label">{collision_label}</span>'
                '</div>'
                '<p class="url-value"><span>원래 URL</span>'
                f'<code>{escaped_url}</code></p>'
                '<p class="short-code"><span>단축 코드</span>'
                f'<code>{escaped_code}</code></p>'
                '<div class="hash-facts">'
                f'<span>호너 해시값: <strong>{original_hash}</strong></span>'
                f'<span>실제 저장 위치: <strong>버킷 {slot_index}</strong></span>'
                f'<span>탐지 경로: <strong class="probe-path">{path_text}'
                '</strong></span>'
                f'<span class="collision-label">{collision_label}</span>'
                '</div>'
            )
            self._append_horner_trace(fragments, table, url)
            fragments.append("</li></ol></section>")
        return fragments

    def _send_table_page(self, strategy):
        shortener = self.server.get_shortener(strategy)
        table = shortener._url_to_code
        if isinstance(table, LinearProbingHashTable):
            bucket_sections = self._render_linear_probing_buckets(table)
            strategy_label = "선형 탐지"
            strategy_description = (
                "각 URL은 호너 해시로 시작 버킷을 정한 뒤 빈 슬롯을 찾을 때까지 "
                "다음 슬롯으로 이동합니다. 실제 저장 슬롯과 탐지 경로를 표시합니다."
            )
        else:
            bucket_sections = self._render_chaining_buckets(table)
            strategy_label = "개별 체이닝"
            strategy_description = (
                "각 버킷의 연결 리스트는 실제 URL→코드 해시 테이블에서 "
                "가져옵니다. 항목별 호너 계산과 체인 위치를 표시합니다."
            )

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
    .table-toolbar {{ display: flex; flex-wrap: wrap; align-items: center;
      gap: 10px; margin: 0 0 20px; }}
    .table-toolbar label {{ color: #536078; font-size: .9rem; font-weight: 700; }}
    .table-toolbar select {{ min-width: 190px; padding: 9px 11px;
      border: 1px solid #d6dce8; border-radius: 9px; background: white; font: inherit; }}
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
    .probe-path {{ font-family: ui-monospace, SFMono-Regular, monospace; }}
    details {{ margin-top: 12px; border-top: 1px solid #edf0f5; padding-top: 10px; }}
    summary {{ color: #3158d8; font-size: .84rem; font-weight: 700; cursor: pointer; }}
    .trace {{ display: grid; gap: 5px; max-height: 300px; overflow: auto;
      margin: 10px 0 0; padding-left: 26px; color: #596579; font-size: .76rem; }}
    .trace li {{ overflow-wrap: anywhere; }}
  </style>
</head>
<body>
  <main>
    <a class="back" href="/?strategy={strategy}">← URL 단축기로 돌아가기</a>
    <div class="table-toolbar">
      <label for="table-strategy">표시 방식</label>
      <form action="/table" method="get">
        <select id="table-strategy" name="strategy" onchange="this.form.submit()">
          <option value="chaining"{" selected" if strategy == "chaining" else ""}>개별 체이닝</option>
          <option value="linear_probing"{" selected" if strategy == "linear_probing" else ""}>선형 탐지</option>
        </select>
      </form>
    </div>
    <div class="eyebrow">Live data structure</div>
    <h1>해시 테이블 시각화 · {strategy_label}</h1>
    <p class="intro">{strategy_description}
      문자별 호너 계산 과정과 충돌 여부도 확인할 수 있습니다.</p>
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
