# Native workflow and transport checks

## Controlled transport on 19d1d1d

The Windows executable was identified before launch by SHA-256 `83c4289b830368c7dc086085fb804f90722151995da6d715fe71a48dba5ef608`. Its embedded source digest was `03904cd3f80e6a64cff04be8fdd3b5b7db6f892e77a948b508a9f40450847739`. Every test used a separate private data directory, actual imports and public loopback application routes. The synthetic transport supplies failure responses under an ephemeral key and scoped CA. The frozen application exercised its gateway client, verification dispatcher, SQL-backed review queue and local pricing. External model quality was outside this diagnostic.

| Controlled condition | HTTPS requests received by local test server | Observable result |
| --- | ---: | --- |
| HTTP 429, retry_after_s 0.5 | 2 | 3.032 s between requests, one retry, rate_limit review |
| Withheld response, 4 s overall limit | 1 | Fallback after 4.047 s, timeout attempt and review |
| HTTP 503 | 1 | Server failure and provider_error review |
| Closed connection before response | 1 | Unavailable failure and provider_error review |
| Malformed tool arguments | 2 | Dispatcher rejected both submissions with MALFORMED_TOOL_JSON |
| Unsupported commercial price in submit_answer | 1 | Unsupported amount replaced, linked verifier_reject review |

Every fallback preserved the supplied revised quantity of three and the SKU and dimensions. The first two-piece quote remained in the conversation history, independently recomputed totals matched, and CRM, stock and workflow facts were unchanged. No requests were forwarded to an external provider and the injected faults consumed zero Basis allowance.

Two additional diagnostics are preserved. The natural Russian correction «Измените только количество на 3 штуки» produced a spurious invalid quantity on this build and prevented provider dispatch. The actual transport checks used the equally explicit «Теперь 3 штуки». Separately, a one-second limit triggered the two-second minimum-attempt guard before any socket request. The successful timeout case used four seconds and an observed request received by the server.

The portable JSON record is `.qa/controlled-native-19-redacted.json`, SHA-256 `83a043a7b5bc1afbbfba086cb4380bcab7d5764de418a02687a63c502399b66c`. The earlier failed controls remain in the source reports referenced there. Fixtures were confined to the failing transport: the local pricing, customer records, warehouse, business decisions and reviews all came from the actual executable.

## T36 scoped HTTP egress denial

A separate observed HTTPS request reached the nonforwarding child-process proxy as `CONNECT egress-blocked.invalid:443`. It returned 502 without opening an onward socket. The same running executable reported an unavailable-provider fallback, created its review item, and returned the independently checked 1,302.72 tenge total. While this gateway profile remained active, a second public local quote produced 324.00 tenge. Real stock search found the unique usable piece, CRM returned the 700 imported applications, and the analytics counts for M1–M5 matched a separate CSV recount (136, 151, 121, 157, 135). These business operations issued zero additional proxy requests. The executable closed and the temporary TLS materials were removed.

**T36 application HTTP egress denied: passed. Host-wide network disabled: not_run.** The proxy, certificate bundle and test secret belonged only to this run. The first-party CA/root store, global environment and production repository inputs were untouched. The portable report is `.qa/native-egress-19-01/egress-report.json`, SHA-256 `3ff134ec63c0d458e63aaedda0e287bea0fe6e8aa322a28fc1dc87fc8c05d831`.

## Prepared N03, N04, N06 and offline N07 on the successor executable

The field protocol in `.qa/native_n03_04_06_07.py` requires an exact executable hash and stamped build commit. It imports two ordinary pieces and two known orders via the public import API, then creates a normal workspace. The controller checks the baseline priority, joint geometry for quantity one and two, reservation of the alternative, and changed pending demand. Separate paired conversations present the same real SKU clarification and choose different offered replies. One permits a calculated price per square metre, the other requires the manager. The workflow control changes an open order's action by binding a real confirmed quote and then tests an actual stock conflict. An offline missing rate must create a matching review item while CRM and stock remain unchanged. The integrated candidate's owner schedules these runs. At this checkpoint these four scenarios on the successor executable remain **not_run**.


