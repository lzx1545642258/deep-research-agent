"""
统一评测引擎：一次真跑、多层复用（L2/L3/L4 同源判定）

- L2 工具契约：有效工具调用（status=success 且返回非空）
- L3 路由：expected_subagents 集合全命中
- L4 质量：db=程序化 golden；rag=数字忠实(代码)+语义忠实(LLM)；web=rubric 覆盖；report=产物确定性+内容 LLM

统计：每个用例真跑 n 次（默认 L4 全量 n=3），报告 mean/min/max 与 pass^k，
阈值判定基于聚合而非单次采样；infra 错误与质量失败分开统计。

运行（项目根目录）：
    .venv/bin/python -m evaluation.run_eval                 # 全量
    .venv/bin/python -m evaluation.run_eval --category db   # 只跑某类
    .venv/bin/python -m evaluation.run_eval <case_id>       # 只跑某条
    .venv/bin/python -m evaluation.run_eval --n 3           # 指定重复采样次数（默认 3）
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

from evaluation.checks.deterministic import check_report_artifacts
from evaluation.checks.health import unavailable_services
from evaluation.checks.trace_checks import (
    check_effective_tool,
    check_routing,
)
from evaluation.datasets import CATEGORIES, cases_by_category
from evaluation.judges.metrics import (
    has_refusal_marker,
    judge_db,
    judge_rag,
    judge_report_content,
    judge_web,
)
from evaluation.runner import RunBundle, run_case

REPORTS_DIR = Path(__file__).parent / "reports"
_DEFAULT_N = 3  # L4 全量重复采样（用户已确认）


# ---------------------------------------------------------------------------
# 单用例判定
# ---------------------------------------------------------------------------


def _evaluate_l2(bundle: RunBundle, case: dict) -> dict[str, Any]:
    if bundle.error:
        return {"passed": False, "reason": f"infra: {bundle.error}", "infra": True}
    fails = []
    for tool in case.get("expected_tools", []):
        ok, msg = check_effective_tool(bundle, tool)
        if not ok:
            fails.append(msg)
    return {
        "passed": not fails,
        "reason": "；".join(fails) if fails else "工具契约通过",
        "infra": False,
    }


def _evaluate_l3(bundle: RunBundle, case: dict) -> dict[str, Any]:
    if bundle.error:
        return {"passed": False, "reason": f"infra: {bundle.error}", "infra": True}
    ok, msg = check_routing(bundle, case.get("expected_subagents", []))
    return {"passed": ok, "reason": msg, "infra": False}


def _evaluate_l4(bundle: RunBundle, case: dict) -> dict[str, Any]:
    if bundle.error:
        return {
            "score": None, "passed": False, "reason": f"infra: {bundle.error}",
            "infra": True, "needs_review": False,
        }
    category = case["category"]
    if category == "db":
        return judge_db(case, bundle)
    if category == "ragflow":
        return judge_rag(case, bundle)
    if category == "web":
        return judge_web(case, bundle)
    if category == "report":
        artifacts = check_report_artifacts(
            bundle.session_dir, case.get("format"), case.get("min_words", 0)
        )
        content = judge_report_content(case, bundle)
        passed = artifacts["passed"] and content["passed"]
        reason = (
            f"产物检查={'通过' if artifacts['passed'] else '失败'}"
            f"（字数={artifacts['word_count']}，格式_ok={artifacts['format_ok']}）；"
            f"内容 score={content['score']}：{content['reason']}"
        )
        return {
            "score": content["score"] if artifacts["passed"] else 0.0,
            "passed": passed,
            "reason": reason,
            "judge": "deterministic+llm",
            "needs_review": content.get("needs_review", False),
            "artifacts": {k: artifacts[k] for k in ("word_count", "format_ok", "file_exists")},
        }
    raise ValueError(f"未知类别：{category}")


def _refusal_signal(case: dict, bundle: RunBundle) -> bool:
    """拒答题：是否出现『明说无资料』的措辞（软信号，提示需人工复核）。"""
    if case.get("expect") != "refusal":
        return True
    return has_refusal_marker(bundle.final_message)


# ---------------------------------------------------------------------------
# 单用例多轮执行 + 聚合
# ---------------------------------------------------------------------------


async def _evaluate_case(case: dict, run_id: str, n: int) -> dict[str, Any]:
    rows = []
    for i in range(n):
        sub_run = f"{run_id}_{i}"
        try:
            bundle = await run_case(case, run_id=sub_run)
        except Exception as e:  # run_case 之外的意外异常（如 run_case 本身抛错）
            bundle = RunBundle(
                case_id=case["id"], run_id=sub_run, query=case["query"],
                error=f"infra: {type(e).__name__}: {e}",
            )
        rows.append({
            "run": sub_run,
            "l2": _evaluate_l2(bundle, case),
            "l3": _evaluate_l3(bundle, case),
            "l4": _evaluate_l4(bundle, case),
            "refusal_marker": _refusal_signal(case, bundle),
            "elapsed": bundle.elapsed_seconds,
            "error": bundle.error,
        })

    def _pass_rate(layer: str) -> float:
        vals = [r[layer]["passed"] for r in rows]
        return sum(1 for v in vals if v) / len(vals)

    def _stable(layer: str) -> tuple[bool, int]:
        """pass^k（稳定率）：有效采样（非 infra）全部通过才算稳。

        infra（系统故障）不计入「不稳定」，否则网络抖动会污染稳定性结论；
        全部 infra 时判为不稳定并留给 needs_review。
        """
        valid = [r[layer]["passed"] for r in rows if not r["error"]]
        return (len(valid) > 0 and all(valid)), len(valid)

    l4_stable, l4_valid_runs = _stable("l4")
    scores = [r["l4"]["score"] for r in rows if r["l4"]["score"] is not None]
    infra = [r for r in rows if r["error"]]
    return {
        "id": case["id"],
        "category": case["category"],
        "n": n,
        "l2_pass_rate": _pass_rate("l2"),
        "l3_pass_rate": _pass_rate("l3"),
        "l4_pass_rate": _pass_rate("l4"),
        "l4_mean": round(sum(scores) / len(scores), 3) if scores else None,
        "l4_min": min(scores) if scores else None,
        "l4_max": max(scores) if scores else None,
        "l4_stable": l4_stable,
        "l4_valid_runs": l4_valid_runs,
        "infra_runs": len(infra),
        "needs_review": any(r["l4"].get("needs_review") for r in rows),
        "refusal_missing": any(not r["refusal_marker"] for r in rows if not r["error"]),
        "rows": rows,
    }


# ---------------------------------------------------------------------------
# 汇总与报告
# ---------------------------------------------------------------------------


def _summarize(results: list[dict]) -> dict[str, Any]:
    def layer_summary(key: str) -> dict[str, Any]:
        rates = [r[key] for r in results]
        passed_cases = sum(1 for v in rates if v >= 0.5)
        return {
            "passed_cases": passed_cases,
            "total_cases": len(rates),
            "mean_pass_rate": round(sum(rates) / len(rates), 3) if rates else None,
        }

    stable_cases = sum(1 for r in results if r.get("l4_stable"))
    return {
        "l2": layer_summary("l2_pass_rate"),
        "l3": layer_summary("l3_pass_rate"),
        "l4": layer_summary("l4_pass_rate"),
        "mean_l4_score": round(
            sum(r["l4_mean"] for r in results if r["l4_mean"] is not None)
            / max(1, sum(1 for r in results if r["l4_mean"] is not None)), 3
        ),
        "l4_stability": {
            "stable_cases": stable_cases,
            "total_cases": len(results),
            "rate": round(stable_cases / len(results), 3) if results else None,
        },
        "unstable_cases": [r["id"] for r in results if not r.get("l4_stable")],
        "infra_runs": sum(r["infra_runs"] for r in results),
        "needs_review_cases": [r["id"] for r in results if r["needs_review"]],
        "refusal_missing_cases": [r["id"] for r in results if r["refusal_missing"]],
    }


def _load_previous_baseline() -> tuple[str | None, dict[str, float]]:
    if not REPORTS_DIR.exists():
        return None, {}
    reports = sorted(REPORTS_DIR.glob("eval_*.json"))
    if not reports:
        return None, {}
    prev = json.loads(reports[-1].read_text(encoding="utf-8"))
    prev_scores = {r["id"]: r.get("l4_mean") for r in prev.get("cases", [])}
    return reports[-1].name, prev_scores


def _write_report(results: list[dict], summary: dict[str, Any], run_id: str) -> Path:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    prev_name, prev_scores = _load_previous_baseline()
    for r in results:
        prev_score = prev_scores.get(r["id"])
        r["l4_delta"] = (
            round(r["l4_mean"] - prev_score, 3)
            if r["l4_mean"] is not None and prev_score is not None
            else None
        )
    payload = {
        "run_id": run_id,
        "baseline": prev_name,
        "summary": summary,
        "cases": results,
    }
    path = REPORTS_DIR / f"eval_{run_id}.json"
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def _print(results: list[dict], summary: dict[str, Any], run_id: str) -> None:
    print(f"\n{'=' * 64}")
    print(f"评测完成 run_id={run_id}")
    print(f"L2 通过 {summary['l2']['passed_cases']}/{summary['l2']['total_cases']} 用例")
    print(f"L3 通过 {summary['l3']['passed_cases']}/{summary['l3']['total_cases']} 用例")
    print(f"L4 通过 {summary['l4']['passed_cases']}/{summary['l4']['total_cases']} 用例"
          f"（平均分 {summary['mean_l4_score']}）")
    stab = summary["l4_stability"]
    k = results[0].get("n", "k") if results else "k"
    print(f"L4 pass^k（k={k}，{k} 次全部通过）{stab['stable_cases']}/{stab['total_cases']} 用例")
    print(f"infra 失败 {summary['infra_runs']} 次")
    if summary["needs_review_cases"]:
        print(f"需人工复核：{summary['needs_review_cases']}")
    if summary["refusal_missing_cases"]:
        print(f"拒答题未明说『无资料』：{summary['refusal_missing_cases']}")
    if summary["unstable_cases"]:
        print(f"pass^k 未过（非全过）：{summary['unstable_cases']}")
    print(f"\n{'':<2} {'case':<28} {'cat':<8} {'L2':<5} {'L3':<5} {'L4':<5} {'pass^k':<6} {'mean':<6} {'min/max':<12} {'Δ'}")
    for r in results:
        delta = r.get("l4_delta")
        delta_s = "" if delta is None else f"{delta:+.2f}"
        mark = "✅" if r["l4_pass_rate"] >= 0.5 else "❌"
        p2 = f"{r['l2_pass_rate']:.0%}"
        p3 = f"{r['l3_pass_rate']:.0%}"
        p4 = f"{r['l4_pass_rate']:.0%}"
        stable_s = "✅" if r.get("l4_stable") else "❌"
        mean_s = "—" if r["l4_mean"] is None else f"{r['l4_mean']}"
        mn = "—" if r["l4_min"] is None else f"{r['l4_min']}"
        mx = "—" if r["l4_max"] is None else f"{r['l4_max']}"
        print(
            f"{mark} {r['id']:<27} {r['category']:<8} "
            f"{p2:<5} {p3:<5} {p4:<5} {stable_s:<3} "
            f"{mean_s:<6} {mn}/{mx:<10} {delta_s}"
        )


# ---------------------------------------------------------------------------
# 入口
# ---------------------------------------------------------------------------


async def main() -> int:
    parser = argparse.ArgumentParser(description="深研多智能体统一评测（L2/L3/L4 同源）")
    parser.add_argument("case_ids", nargs="*")
    parser.add_argument("--category", choices=list(CATEGORIES))
    parser.add_argument("--n", type=int, default=_DEFAULT_N, help="每用例重复采样次数")
    parser.add_argument("--layer", choices=["l2", "l3", "l4"])
    args = parser.parse_args()

    cases = cases_by_category(args.category)
    if args.case_ids:
        cases = [c for c in cases if c["id"] in args.case_ids]
    if not cases:
        print("未找到匹配用例")
        return 1

    # 环境门控：依赖服务不可用的品类直接跳过（不硬挂、不浪费 token）
    skipped, runnable = [], []
    for c in cases:
        missing = unavailable_services(c.get("env_tags", []))
        (skipped if missing else runnable).append((c, missing))
    for c, missing in skipped:
        print(f"⏭  {c['id']}: 依赖服务不可用，跳过 {missing}")
    if not runnable:
        print("无可运行用例")
        return 1

    run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    print(f"开始评测 {len(runnable)} 条用例，每用例 n={args.n} 次真跑 ...\n")

    results = []
    for c, _missing in runnable:
        print(f"=== [{c['category']}] {c['id']}: {c['query'][:40]} ===")
        result = await _evaluate_case(c, run_id, args.n)
        results.append(result)
        print(f"    L2={result['l2_pass_rate']:.0%} L3={result['l3_pass_rate']:.0%} "
              f"L4={result['l4_pass_rate']:.0%} mean={result['l4_mean']} "
              f"infra={result['infra_runs']}")

    summary = _summarize(results)
    path = _write_report(results, summary, run_id)
    _print(results, summary, run_id)
    print(f"\n报告已保存: {path}")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
