# Docknote

**Future AGI Hacks · Track 01 · Real business problems**

A print shop orders 24 cartons. A docket lists 16 for today's delivery and the receiver counts 16. Reporting eight missing would create a false claim. Docknote separates today's dispatch from the remaining order, checks condition notes, suggests an inspection and prepares an evidence-linked supplier draft when appropriate.

The application is a single-user local prototype with five fictional deliveries. It has no account, outbound messaging or paid model calls. The initial installation needs public Python packages and two model files. The app, local scorecard and subsequent evaluations run on CPU.

## Try it on Windows

Use 64-bit Python 3.12 on a recent x86-64 PC. From this directory in PowerShell run

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe model_io.py
.\.venv\Scripts\python.exe app.py
```

Open [the local desk](http://127.0.0.1:8766/) in a browser. Leave the terminal running and press Ctrl+C there to stop. For a busy port use `app.py --port 8767` and the address printed by the program. No environment keys are needed. On other supported x86-64 systems use the corresponding virtual environment interpreter. Windows was tested.

1. Choose **Split shipment** and review the load. All 16 dispatched cartons arrived. A separate balance of eight remains on order.
2. Choose **Ivory stock**. The 18 counted cartons include two damaged ones. Inspect the evidence and expand the Future AGI trace. Approve the local draft to enable copying. Nothing is sent.
3. Change the count to 19. The old approval disappears and the result must be recalculated.
4. Choose **Unclear note** and review. The agent requests human inspection. Record `1 wet carton.` and run it again. The new note establishes one damaged carton among those received. The model suggests a question to check the packaging.
5. Open **Evaluation** for a recorded run and the before/after results.

## Decision boundary

The agent reads a paired order and docket, checks the physical count and condition, selects relevant procedures, retrieves an inspection question where needed, then prepares or withholds a draft. It retains only the newest approvable draft in process memory. A subsequent run invalidates it. Approval is single use and expires after 15 minutes. Closing the server discards this state.

- **Observed facts.** Quantities come solely from the three displayed inputs. Damage is a subset of the physical count. Overcounts, impossible counts and unknown conditions require review.
- **Condition grammar.** A receiver can record a clear state such as `No visible damage.`, `Cartons intact.` or `No damage.`, or a single count such as `2 cartons damaged.`, `1 wet carton.` or `Torn cartons: 1`. The parser accepts a small English vocabulary and checks the whole note. It declines open-ended stories or competing claims.
- **Local model.** A cross-encoder ranks five handbook passages for each selected procedure. A deterministic check selects the applicable clause even if the top match is wrong. For an ambiguous or damaged load, the model independently ranks five safe inspection questions against the actual note. The chosen question is advisory and can be generic or inappropriate. Its text never determines a quantity or enters the supplier note.
- **Human decision.** The operator checks the evidence and any proposed message. The copy action affects only the local clipboard. The app cannot send email, order goods, take payment or promise a refund.

## Reproduce the tests

```powershell
.\.venv\Scripts\python.exe -B -m unittest -v test_docknote
.\.venv\Scripts\python.exe -m pip install -r evaluation-requirements.txt
.\.venv\Scripts\python.exe -B evaluate.py
.\.venv\Scripts\python.exe -B report.py
```

The optional evaluation dependencies are larger than the app dependencies. Use a fresh extraction to preserve the included [report](evaluation.html) and [raw results](results.json) as timings change. The report is also served at `/evaluation.html`.

- [Future AGI traceAI](https://github.com/future-agi/traceAI) wraps the live review and every tool call with a local span. The provider uses an in-memory exporter. The report shows the actual recorded timings for the two-issue example. The running app displays fresh timings.
- [Future AGI ai-evaluation](https://pypi.org/project/ai-evaluation/1.1.0/) runs its local case-sensitive `Equals` metric on a serialised triple of status, shortage and damage. No hosted evaluator is used. The evaluation script blocks outside Python socket requests.
- On [32 labelled development examples](examples.csv), comparing physical counts with the whole order gave **27/32** exact matches. Using the dispatched quantity gave **32/32**. Five split-shipment examples account for the difference. Eighteen of the 32 produced no supplier draft. The comparison is a controlled replay of two policies. It does not predict operating accuracy. The test set was constructed for this project and was visible during development.
- [Ten live and unit checks](test_docknote.py) exercise the HTTP boundaries, trace structure, quantities, draft expiry and approval, and an intentionally bad ranking.

## Scope and attribution

Single delivery per example. The docket and order are paired in the fixture. The prototype has no barcode reader, multi-shipment history or identity verification. Do not use it for live commercial decisions without operational review.

The [MiniLM reranker](https://huggingface.co/cross-encoder/ms-marco-MiniLM-L6-v2/tree/233902d25c440f23af6f7d6e94d2946bac0bee0a) is downloaded separately, with both hashes pinned in `model_io.py`. Its model card and applicable terms remain with the provider. The project uses ONNX Runtime, NumPy and the Future AGI Python SDKs. No model weights or external packages are included here.

OpenAI Codex assisted with the idea, software, illustrations, fictional examples, testing, documentation and demonstration. The agent uses local ranking, explicit rules and templates. No generative model writes the outgoing text.
