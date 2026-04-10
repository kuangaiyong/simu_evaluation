"""
报告导出 API 路由
"""

import io
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.evaluation import EvaluationResult, EvaluationTask

router = APIRouter()


@router.get("/report/task/{task_id}/excel")
async def export_task_excel(task_id: int, db: AsyncSession = Depends(get_db)):
    """导出任务评价结果为 Excel"""
    task, results = await _get_task_results(db, task_id)

    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment

    wb = Workbook()
    ws = wb.active
    ws.title = "评价结果"

    # 表头
    headers = [
        "序号", "提示词", "生成图片", "参考图片",
        "语义一致性", "图像质量", "安全合规", "综合分",
        "结论", "不采用理由",
        "CLIP", "MUSIQ", "SSIM",
        "LLM触发", "耗时(ms)",
    ]
    header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)

    for col, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col, value=header)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center")

    # 数据行
    verdict_map = {"adopt": "采用", "reject": "不采用", "warning": "警告"}
    verdict_colors = {
        "adopt": "C6EFCE",
        "reject": "FFC7CE",
        "warning": "FFEB9C",
    }

    for idx, r in enumerate(results, 1):
        row = idx + 1
        ws.cell(row=row, column=1, value=idx)
        ws.cell(row=row, column=2, value=r.prompt[:100])
        ws.cell(row=row, column=3, value=r.generated_image_url)
        ws.cell(row=row, column=4, value=r.reference_image_url or "")
        ws.cell(row=row, column=5, value=float(r.semantic_score or 0))
        ws.cell(row=row, column=6, value=float(r.quality_score or 0))
        ws.cell(row=row, column=7, value=float(r.safety_score or 0) if r.safety_score else "N/A")
        ws.cell(row=row, column=8, value=float(r.overall_score or 0))

        verdict_cell = ws.cell(row=row, column=9, value=verdict_map.get(r.verdict, r.verdict or ""))
        if r.verdict in verdict_colors:
            verdict_cell.fill = PatternFill(
                start_color=verdict_colors[r.verdict],
                end_color=verdict_colors[r.verdict],
                fill_type="solid",
            )

        ws.cell(row=row, column=10, value=r.reject_reasons or "")
        ws.cell(row=row, column=11, value=float(r.clip_score) if r.clip_score else "")
        ws.cell(row=row, column=12, value=float(r.musiq_score) if r.musiq_score else "")
        ws.cell(row=row, column=13, value=float(r.ssim_score) if r.ssim_score else "")
        ws.cell(row=row, column=14, value="是" if r.llm_triggered else "否")
        ws.cell(row=row, column=15, value=r.total_latency_ms or 0)

    # 自动列宽
    for col in ws.columns:
        max_len = max(len(str(cell.value or "")) for cell in col)
        ws.column_dimensions[col[0].column_letter].width = min(50, max(12, max_len + 2))

    # 输出
    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)

    filename = f"评价报告_任务{task_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
    return StreamingResponse(
        buffer,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{filename}"},
    )


@router.get("/report/task/{task_id}/summary")
async def get_task_summary(task_id: int, db: AsyncSession = Depends(get_db)):
    """获取任务评价统计摘要"""
    task, results = await _get_task_results(db, task_id)

    if not results:
        return {"task_id": task_id, "total": 0, "message": "暂无评价结果"}

    total = len(results)
    adopt_count = sum(1 for r in results if r.verdict == "adopt")
    reject_count = sum(1 for r in results if r.verdict == "reject")
    warning_count = sum(1 for r in results if r.verdict == "warning")

    avg_semantic = sum(float(r.semantic_score or 0) for r in results) / total
    avg_quality = sum(float(r.quality_score or 0) for r in results) / total
    avg_overall = sum(float(r.overall_score or 0) for r in results) / total
    avg_latency = sum(r.total_latency_ms or 0 for r in results) / total
    llm_triggered_count = sum(1 for r in results if r.llm_triggered)

    safety_results = [r for r in results if r.safety_score is not None]
    avg_safety = (
        sum(float(r.safety_score) for r in safety_results) / len(safety_results)
        if safety_results else None
    )

    return {
        "task_id": task_id,
        "total": total,
        "adopt_count": adopt_count,
        "reject_count": reject_count,
        "warning_count": warning_count,
        "adopt_rate": round(adopt_count / total * 100, 1),
        "avg_semantic_score": round(avg_semantic, 2),
        "avg_quality_score": round(avg_quality, 2),
        "avg_safety_score": round(avg_safety, 2) if avg_safety is not None else None,
        "avg_overall_score": round(avg_overall, 2),
        "avg_latency_ms": round(avg_latency),
        "llm_triggered_count": llm_triggered_count,
        "llm_trigger_rate": round(llm_triggered_count / total * 100, 1),
    }


async def _get_task_results(
    db: AsyncSession, task_id: int
) -> tuple[EvaluationTask, list[EvaluationResult]]:
    stmt = select(EvaluationTask).where(EvaluationTask.id == task_id)
    row = await db.execute(stmt)
    task = row.scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")

    stmt = (
        select(EvaluationResult)
        .where(EvaluationResult.task_id == task_id)
        .order_by(EvaluationResult.id)
    )
    rows = await db.execute(stmt)
    results = list(rows.scalars().all())
    return task, results
