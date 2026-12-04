from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from typing import Any, Dict, List

import httpx
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.chatbot.prompts import SYSTEM_PROMPT
from app.chatbot.tools import TOOL_DEFINITIONS, ChatbotToolbox
from app.config import get_settings
from app.models.conversation import ChatConversation, ChatMessage, ChatToolCall
from app.schemas.chat import (
    ChatConversationDetail,
    ChatConversationOut,
    ChatMessageOut,
    ChatMessageRequest,
    StructuredBlock,
    ToolCallTrace,
)

KNOWN_CITIES = [
    "pune",
    "mumbai",
    "delhi",
    "new delhi",
    "bengaluru",
    "bangalore",
    "chennai",
    "kolkata",
    "hyderabad",
    "london",
    "tokyo",
    "new york",
    "paris",
    "nagpur",
    "nashik",
]


def _detect_language(text: str, requested_lang: str) -> str:
    if any("\u0900" <= ch <= "\u097f" for ch in text):
        if any(w in text for w in ["आहे", "उद्या", "पाऊस", "पुणे", "हवामान", "किती", "माहिती"]):
            return "mr"
        return "hi"
    low = text.lower()
    if "marathi" in low or "मराठी" in text:
        return "mr"
    if "hindi" in low or "हिन्दी" in text or "हिंदी" in text:
        return "hi"
    return requested_lang


def _extract_cities(question: str, default_city: str) -> List[str]:
    low = question.lower()
    found: List[str] = []
    for city in KNOWN_CITIES:
        if re.search(rf"\b{re.escape(city)}\b", low):
            canonical = "New Delhi" if city == "delhi" else ("Bengaluru" if city == "bangalore" else city.title())
            if canonical not in found:
                found.append(canonical)
    # Also detect "compare X and Y" or "in <City>" pattern for unlisted cities
    if not found:
        m = re.search(r"\bcompare\s+([A-Za-z\s]+?)\s+(?:and|vs|with)\s+([A-Za-z\s]+?)(?:\?|$|\s+for\b)", question, re.I)
        if m:
            found.extend([m.group(1).strip().title(), m.group(2).strip().title()])
    if not found:
        m2 = re.search(r"\b(?:in|at|for)\s+([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)?)", question)
        if m2 and m2.group(1).lower() not in {"today", "tomorrow", "india", "climateiq"}:
            found.append(m2.group(1).strip())
    return found or [default_city]


async def _run_llm_with_tools(
    question: str,
    history: List[Dict[str, str]],
    page_context: Dict[str, Any],
    toolbox: ChatbotToolbox,
) -> tuple[str, List[Dict[str, Any]], List[Dict[str, Any]]]:
    """
    If GEMINI_API_KEY or OPENAI_API_KEY is configured, executes a true multi-turn tool-calling
    loop against the LLM API. Raises if provider is unconfigured or unreachable so caller
    cleanly falls back to the deterministic grounded tool router.
    """
    settings = get_settings()
    provider = settings.llm_provider.lower().strip()
    api_key = settings.llm_api_key.strip()
    if provider in ("none", "") or not api_key:
        raise RuntimeError("No external LLM provider configured")

    traces: List[Dict[str, Any]] = []
    tool_outputs: List[Dict[str, Any]] = []
    context_note = f"Current dashboard context: {json.dumps(page_context)}"

    if provider == "openai":
        openai_tools = [
            {
                "type": "function",
                "function": {
                    "name": t["name"],
                    "description": t["description"],
                    "parameters": t["parameters"],
                },
            }
            for t in TOOL_DEFINITIONS
        ]
        msgs: List[Dict[str, Any]] = [
            {"role": "system", "content": f"{SYSTEM_PROMPT}\n\n{context_note}"},
            *history[-8:],
            {"role": "user", "content": question},
        ]
        async with httpx.AsyncClient(timeout=25.0) as client:
            for _ in range(4):
                resp = await client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {api_key}"},
                    json={
                        "model": settings.llm_model or "gpt-4o-mini",
                        "messages": msgs,
                        "tools": openai_tools,
                        "temperature": 0.2,
                    },
                )
                resp.raise_for_status()
                choice = resp.json()["choices"][0]["message"]
                calls = choice.get("tool_calls") or []
                if not calls:
                    return str(choice.get("content") or ""), traces, tool_outputs
                msgs.append(choice)
                for call in calls[:4]:
                    fn_name = call["function"]["name"]
                    fn_args = json.loads(call["function"].get("arguments") or "{}")
                    res, trace = await toolbox.execute(fn_name, fn_args)
                    traces.append(trace)
                    tool_outputs.append({"tool": fn_name, "result": res})
                    msgs.append(
                        {
                            "role": "tool",
                            "tool_call_id": call["id"],
                            "content": json.dumps(res)[:6000],
                        }
                    )
        return "Retrieved tool data successfully.", traces, tool_outputs

    if provider == "gemini":
        model_id = settings.llm_model or "gemini-2.5-flash"
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_id}:generateContent?key={api_key}"
        gemini_tools = [{"functionDeclarations": TOOL_DEFINITIONS}]
        contents: List[Dict[str, Any]] = [
            {
                "role": "user",
                "parts": [{"text": f"System instructions:\n{SYSTEM_PROMPT}\n{context_note}"}],
            },
            {"role": "model", "parts": [{"text": "Understood. I will always invoke ClimateIQ tools before answering."}]},
        ]
        for h in history[-6:]:
            contents.append(
                {
                    "role": "model" if h["role"] == "assistant" else "user",
                    "parts": [{"text": h["content"]}],
                }
            )
        contents.append({"role": "user", "parts": [{"text": question}]})

        async with httpx.AsyncClient(timeout=25.0) as client:
            for _ in range(4):
                resp = await client.post(url, json={"contents": contents, "tools": gemini_tools})
                resp.raise_for_status()
                cand = resp.json()["candidates"][0]["content"]
                contents.append(cand)
                parts = cand.get("parts") or []
                fn_calls = [p["functionCall"] for p in parts if "functionCall" in p]
                if not fn_calls:
                    text = "\n".join(p.get("text", "") for p in parts).strip()
                    return text, traces, tool_outputs
                fn_responses = []
                for fc in fn_calls[:4]:
                    res, trace = await toolbox.execute(fc["name"], fc.get("args") or {})
                    traces.append(trace)
                    tool_outputs.append({"tool": fc["name"], "result": res})
                    fn_responses.append(
                        {
                            "functionResponse": {
                                "name": fc["name"],
                                "response": res,
                            }
                        }
                    )
                contents.append({"role": "user", "parts": fn_responses})
        return "Retrieved tool data successfully.", traces, tool_outputs

    raise RuntimeError(f"Unsupported LLM provider: {provider}")


async def _run_grounded_fallback(
    question: str,
    page_context: Dict[str, Any],
    toolbox: ChatbotToolbox,
) -> tuple[str, List[Dict[str, Any]], List[StructuredBlock]]:
    """
    Deterministic grounded tool router that analyzes intent + page context, executes
    approved ClimateIQ backend tools against live APIs/ML/DB, and formats structured blocks.
    """
    low = question.lower()
    default_city = str(page_context.get("location_name") or "Pune")
    cities = _extract_cities(question, default_city)
    lang = _detect_language(question, str(page_context.get("language") or "en"))
    page = str(page_context.get("page") or "/")

    traces: List[Dict[str, Any]] = []
    blocks: List[StructuredBlock] = []
    lines: List[str] = []

    # Always attach dashboard context when user references "this graph", "this page", "explain"
    is_explain_page = any(
        k in low for k in ["this graph", "this chart", "this page", "what am i looking at", "explain"]
    )
    if is_explain_page:
        ctx_res, ctx_trace = await toolbox.execute("get_dashboard_context", {})
        traces.append(ctx_trace)
    else:
        ctx_res = page_context

    # 1. Multi-city comparison
    if ("compare" in low or "vs" in low or len(cities) >= 2) and "projection" not in low:
        target_cities = cities if len(cities) >= 2 else [cities[0], "Mumbai" if cities[0] != "Mumbai" else "Pune"]
        comp, trace = await toolbox.execute("compare_locations", {"locations": target_cities})
        traces.append(trace)
        locs = comp.get("locations") or []
        blocks.append(
            StructuredBlock(
                block_type="comparison_cards",
                title="Live location comparison",
                data=locs,
            )
        )
        if len(locs) >= 2:
            a, b = locs[0], locs[1]
            if lang == "hi":
                lines.append(
                    f"{a['location_name']} ({a['temperature_c']}°C, बारिश की संभावना {a['rain_probability_today']}%) "
                    f"और {b['location_name']} ({b['temperature_c']}°C, बारिश की संभावना {b['rain_probability_today']}%) की तुलना नीचे दी गई है।"
                )
            elif lang == "mr":
                lines.append(
                    f"{a['location_name']} ({a['temperature_c']}°C, पावसाची शक्यता {a['rain_probability_today']}%) "
                    f"आणि {b['location_name']} ({b['temperature_c']}°C, पावसाची शक्यता {b['rain_probability_today']}%) यांची थेट तुलना खालीलप्रमाणे आहे."
                )
            else:
                lines.append(
                    f"Here is the live comparison between **{a['location_name']}** "
                    f"({a['temperature_c']}°C, {a['rain_probability_today']}% rain chance) and "
                    f"**{b['location_name']}** ({b['temperature_c']}°C, {b['rain_probability_today']}% rain chance)."
                )
            lines.append(f"Source: Open-Meteo Forecast API (updated {a['timestamp']}).")
        return "\n\n".join(lines), traces, blocks

    city = cities[0]

    # 2. Historical climate / anomaly / "this graph" on Analytics
    if (
        any(k in low for k in ["anomal", "normal", "hotter", "warmer", "history", "historical", "past year", "trend", "पाठीमागे", "सामान्य"])
        or (is_explain_page and "/analytics" in page)
    ):
        yr = int(page_context.get("year") or 2025)
        anom, t1 = await toolbox.execute("calculate_climate_anomaly", {"location": city, "year": yr})
        traces.append(t1)
        blocks.append(
            StructuredBlock(
                block_type="metric_cards",
                title=f"Climate Anomaly Summary ({anom.get('baseline_period', '1991-2020')} baseline)",
                data=[
                    {"label": f"{yr} Mean Temp", "value": f"{anom.get('annual_observed_mean_c')}°C"},
                    {"label": "1991-2020 Baseline", "value": f"{anom.get('annual_baseline_mean_c')}°C"},
                    {"label": "Temperature Anomaly", "value": f"{anom.get('annual_temp_anomaly_c'):+.2f}°C" if anom.get("annual_temp_anomaly_c") is not None else "—"},
                ],
            )
        )
        lines.append(str(anom.get("summary", "")))
        lines.append(f"Pattern detector: {anom.get('isolation_forest_flag', '')}")
        lines.append("Dataset: Open-Meteo ERA5 Historical Reanalysis (gridded reconstruction, not a single gauge).")
        return "\n\n".join(lines), traces, blocks

    # 3. Climate projections 2025-2050
    if any(k in low for k in ["2050", "2030", "2040", "projection", "climate change", "long-term", "cmip"]):
        proj, trace = await toolbox.execute("get_climate_projections", {"location": city})
        traces.append(trace)
        samples = proj.get("sample_years") or []
        blocks.append(
            StructuredBlock(
                block_type="table",
                title=f"CMIP6 Ensemble Temperature Scenarios for {city}",
                data={
                    "columns": ["Year", "Ensemble Mean (°C)", "Model Range (°C)"],
                    "rows": [
                        [
                            str(s["year"]),
                            f"{s['ensemble_mean']}°C",
                            f"{s['ensemble_min']}–{s['ensemble_max']}°C",
                        ]
                        for s in samples
                    ],
                },
            )
        )
        lines.append(
            f"Multi-model CMIP6 climate projections for **{city}** across {', '.join(proj.get('models', []))}:"
        )
        lines.append(str(proj.get("limitations", "")))
        return "\n\n".join(lines), traces, blocks

    # 4. ML Predictions / Accuracy / SHAP / Prediction Lab
    if (
        any(k in low for k in ["ml", "model", "accuracy", "mae", "rmse", "shap", "confidence", "predict", "correction"])
        or (is_explain_page and "/predictions" in page)
    ):
        ml_res, t_ml = await toolbox.execute("get_ml_prediction", {"location": city})
        acc_res, t_acc = await toolbox.execute("get_prediction_accuracy", {"location": city})
        traces.extend([t_ml, t_acc])
        horizons = ml_res.get("horizons") or []
        if horizons:
            h24 = horizons[0]
            blocks.append(
                StructuredBlock(
                    block_type="metric_cards",
                    title=f"ML Calibration ({city} · {h24['horizon_hours']}h horizon)",
                    data=[
                        {"label": "API Baseline", "value": f"{h24['api_temperature_c']}°C"},
                        {"label": "ML Corrected", "value": f"{h24['ml_corrected_temperature_c']}°C"},
                        {"label": "90% Interval", "value": f"{h24['lower_bound_90_c']}–{h24['upper_bound_90_c']}°C"},
                        {"label": "ML Rain Prob", "value": f"{h24['ml_rain_probability_pct']}%"},
                    ],
                )
            )
            top_shap = h24.get("shap_top_features") or []
            if top_shap:
                blocks.append(
                    StructuredBlock(
                        block_type="table",
                        title="Top SHAP Feature Contributions (Prediction Adjustment)",
                        data={
                            "columns": ["Feature", "Input Value", "SHAP Impact (°C)"],
                            "rows": [
                                [s["label"], str(s["value"]), f"{s['shap_value']:+.3f}°C"]
                                for s in top_shap[:5]
                            ],
                        },
                    )
                )
        lines.append(str(acc_res.get("honest_assessment", "")))
        lines.append(
            f"Model version: `{ml_res.get('temp_model_version')}`. "
            "Note: SHAP quantifies model feature attribution, not physical causation."
        )
        return "\n\n".join(lines), traces, blocks

    # 5. Agriculture advisory
    if any(k in low for k in ["farm", "crop", "irrigat", "agricult", "spray", "farmer", "शेती", "पीक", "सिंचन"]):
        ag_res, t_ag = await toolbox.execute("get_agriculture_advisory", {"location": city})
        traces.append(t_ag)
        advs = ag_res.get("advisories") or []
        blocks.append(
            StructuredBlock(
                block_type="risk_badges",
                title=f"Smart Agriculture Advisory · {city}",
                data=[
                    {"name": a["topic"], "level": a["priority"], "detail": a["advisory"]}
                    for a in advs
                ],
            )
        )
        lines.append(
            f"Here are forecast-grounded agricultural advisories for **{city}** (updated {ag_res.get('timestamp')}):"
        )
        for a in advs:
            lines.append(f"- **{a['topic']} ({a['priority']}):** {a['advisory']} ({a['reason']})")
        return "\n\n".join(lines), traces, blocks

    # 6. Risk / Warnings / Official alerts
    if (
        any(k in low for k in ["risk", "alert", "warning", "heatwave", "flood", "storm", "imd", "safe", "धोका"])
        or (is_explain_page and ("/risks" in page or "/alerts" in page))
    ):
        risk_res, t_r = await toolbox.execute("get_weather_risk", {"location": city})
        off_res, t_o = await toolbox.execute("get_official_warnings", {"location": city})
        traces.extend([t_r, t_o])
        risks = risk_res.get("risks") or []
        blocks.append(
            StructuredBlock(
                block_type="risk_badges",
                title=f"48-Hour Risk Estimates · {city}",
                data=[
                    {"name": r["category"], "level": r["level"], "detail": f"{r['value']} — {r['recommended_action']}"}
                    for r in risks
                ],
            )
        )
        lines.append(f"**Rule-based ClimateIQ risk assessment for {city}** (updated {risk_res.get('timestamp')}):")
        for r in risks[:4]:
            lines.append(f"- **{r['category']} ({r['level']}, {r['value']}):** {r['reason']} {r['recommended_action']}")
        lines.append(f"**Official IMD warning feed ({off_res.get('status')}):** {off_res.get('message')}")
        return "\n\n".join(lines), traces, blocks

    # 7. Default: Current Weather + Forecast + Risk briefing (handles "rain tomorrow?", "today's weather?", Hindi/Marathi!)
    cur_res, t_cur = await toolbox.execute("get_current_weather", {"location": city})
    fc_res, t_fc = await toolbox.execute("get_weather_forecast", {"location": city, "days": 5})
    risk_res, t_r = await toolbox.execute("get_weather_risk", {"location": city})
    traces.extend([t_cur, t_fc, t_r])

    daily = fc_res.get("daily") or []
    tomorrow = daily[1] if len(daily) > 1 else (daily[0] if daily else None)

    blocks.append(
        StructuredBlock(
            block_type="metric_cards",
            title=f"Live Conditions · {cur_res['location']}",
            data=[
                {"label": "Temperature", "value": f"{cur_res['temperature_c']}°C"},
                {"label": "Feels Like", "value": f"{cur_res['feels_like_c']}°C"},
                {"label": "Humidity", "value": f"{cur_res['humidity_percent']}%"},
                {"label": "Wind", "value": f"{cur_res['wind_speed_kmh']} km/h"},
            ],
        )
    )
    if daily:
        blocks.append(
            StructuredBlock(
                block_type="table",
                title="Upcoming Forecast",
                data={
                    "columns": ["Date", "Min/Max (°C)", "Rain Prob", "Rainfall"],
                    "rows": [
                        [d["date"], f"{d['min_c']}–{d['max_c']}°C", f"{d['rain_prob_pct']}%", f"{d['rain_mm']} mm"]
                        for d in daily[:4]
                    ],
                },
            )
        )

    is_tomorrow_q = any(k in low for k in ["tomorrow", "rain", "umbrella", "उद्या", "पाऊस", "कल", "बारिश"])
    if lang == "hi":
        lines.append(
            f"**{cur_res['location']}** में अभी तापमान **{cur_res['temperature_c']}°C** "
            f"(महसूस {cur_res['feels_like_c']}°C), नमी **{cur_res['humidity_percent']}%** और हवा **{cur_res['wind_speed_kmh']} km/h** है।"
        )
        if tomorrow:
            lines.append(
                f"कल ({tomorrow['date']}) तापमान **{tomorrow['min_c']}–{tomorrow['max_c']}°C** "
                f"और बारिश की संभावना **{tomorrow['rain_prob_pct']}%** ({tomorrow['rain_mm']} mm) रहने का अनुमान है।"
            )
    elif lang == "mr":
        lines.append(
            f"**{cur_res['location']}** मध्ये सध्या तापमान **{cur_res['temperature_c']}°C** "
            f"(जाणवणारे {cur_res['feels_like_c']}°C), आर्द्रता **{cur_res['humidity_percent']}%** आणि वारा **{cur_res['wind_speed_kmh']} km/h** आहे."
        )
        if tomorrow:
            lines.append(
                f"उद्या ({tomorrow['date']}) तापमान **{tomorrow['min_c']}–{tomorrow['max_c']}°C** "
                f"आणि पावसाची शक्यता **{tomorrow['rain_prob_pct']}%** ({tomorrow['rain_mm']} mm) आहे."
            )
    else:
        lines.append(
            f"Currently in **{cur_res['location']}**: **{cur_res['temperature_c']}°C** "
            f"(feels like {cur_res['feels_like_c']}°C), humidity **{cur_res['humidity_percent']}%**, "
            f"wind **{cur_res['wind_speed_kmh']} km/h**, precipitation **{cur_res['precipitation_mm']} mm**."
        )
        if tomorrow and is_tomorrow_q:
            advice = (
                "Carrying an umbrella is recommended."
                if tomorrow["rain_prob_pct"] >= 45
                else "No heavy rainfall is signaled."
            )
            lines.append(
                f"For **{tomorrow['date']}** (tomorrow): temperature **{tomorrow['min_c']}–{tomorrow['max_c']}°C**, "
                f"rain probability **{tomorrow['rain_prob_pct']}%** (expected **{tomorrow['rain_mm']} mm**). {advice}"
            )
        elif daily:
            lines.append(
                f"Today's rain probability is **{cur_res['rain_chance_today_pct']}%**, "
                f"with elevated risk checks visible in the forecast summary above."
            )

    lines.append(f"Source: {cur_res['source']} · Timestamp: {cur_res['timestamp']} ({cur_res['timezone']}).")
    return "\n\n".join(lines), traces, blocks


async def create_conversation(
    db: AsyncSession, title: str = "New ClimateBot chat", user_id: str | None = None
) -> ChatConversationOut:
    conv = ChatConversation(user_id=user_id, title=title[:200])
    db.add(conv)
    await db.commit()
    await db.refresh(conv)
    return ChatConversationOut(
        id=conv.id,
        title=conv.title,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
        message_count=0,
    )


async def list_conversations(
    db: AsyncSession, user_id: str | None = None, limit: int = 20
) -> List[ChatConversationOut]:
    stmt = select(ChatConversation).options(selectinload(ChatConversation.messages))
    if user_id:
        stmt = stmt.where(ChatConversation.user_id == user_id)
    rows = (await db.scalars(stmt.order_by(desc(ChatConversation.updated_at)).limit(limit))).all()
    return [
        ChatConversationOut(
            id=c.id,
            title=c.title,
            created_at=c.created_at,
            updated_at=c.updated_at,
            message_count=len(c.messages),
        )
        for c in rows
    ]


async def get_conversation_detail(
    db: AsyncSession, conversation_id: str
) -> ChatConversationDetail | None:
    conv = await db.scalar(
        select(ChatConversation)
        .options(selectinload(ChatConversation.messages).selectinload(ChatMessage.tool_calls))
        .where(ChatConversation.id == conversation_id)
    )
    if conv is None:
        return None
    msgs_out = []
    for m in conv.messages:
        meta = m.metadata_json or {}
        blocks = [StructuredBlock(**b) for b in meta.get("structured_blocks", [])]
        traces = [
            ToolCallTrace(
                tool_name=tc.tool_name,
                arguments=tc.arguments_json or {},
                status=tc.status,
                result_summary=tc.result_summary,
                duration_ms=tc.duration_ms,
            )
            for tc in m.tool_calls
        ]
        msgs_out.append(
            ChatMessageOut(
                id=m.id,
                conversation_id=m.conversation_id,
                role="assistant" if m.role == "assistant" else "user",
                content=m.content,
                message_type=m.message_type,
                structured_blocks=blocks,
                tool_calls=traces,
                created_at=m.created_at,
            )
        )
    return ChatConversationDetail(
        id=conv.id,
        title=conv.title,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
        messages=msgs_out,
    )


async def send_chat_message(
    db: AsyncSession,
    conversation_id: str,
    payload: ChatMessageRequest,
    user_id: str | None = None,
) -> ChatMessageOut:
    conv = await db.scalar(
        select(ChatConversation)
        .options(selectinload(ChatConversation.messages))
        .where(ChatConversation.id == conversation_id)
    )
    if conv is None:
        conv = ChatConversation(
            id=conversation_id,
            user_id=user_id,
            title=payload.content[:60],
        )
        db.add(conv)
        await db.flush()
    elif conv.title in ("New ClimateBot chat", "ClimateBot conversation"):
        conv.title = payload.content[:60]

    user_msg = ChatMessage(
        conversation_id=conv.id,
        role="user",
        content=payload.content.strip(),
        message_type="text",
    )
    db.add(user_msg)
    await db.flush()

    page_ctx = payload.context.model_dump() if payload.context else {"page": "/", "location_name": "Pune", "language": "en"}
    toolbox = ChatbotToolbox(db, page_ctx)

    history = [
        {"role": m.role, "content": m.content}
        for m in (conv.messages or [])[-8:]
        if m.role in ("user", "assistant")
    ]

    blocks: List[StructuredBlock] = []
    traces: List[Dict[str, Any]] = []
    try:
        answer_text, traces, _tool_outputs = await _run_llm_with_tools(
            payload.content.strip(), history, page_ctx, toolbox
        )
    except Exception:
        answer_text, traces, blocks = await _run_grounded_fallback(
            payload.content.strip(), page_ctx, toolbox
        )

    bot_msg = ChatMessage(
        conversation_id=conv.id,
        role="assistant",
        content=answer_text,
        message_type="structured" if blocks else "text",
        metadata_json={"structured_blocks": [b.model_dump() for b in blocks]},
    )
    db.add(bot_msg)
    await db.flush()

    trace_schemas: List[ToolCallTrace] = []
    for t in traces:
        db.add(
            ChatToolCall(
                message_id=bot_msg.id,
                tool_name=t["tool_name"],
                arguments_json=t["arguments"],
                status=t["status"],
                result_summary=t["result_summary"],
                duration_ms=t["duration_ms"],
            )
        )
        trace_schemas.append(ToolCallTrace(**t))

    conv.updated_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(bot_msg)

    return ChatMessageOut(
        id=bot_msg.id,
        conversation_id=conv.id,
        role="assistant",
        content=bot_msg.content,
        message_type=bot_msg.message_type,
        structured_blocks=blocks,
        tool_calls=trace_schemas,
        created_at=bot_msg.created_at,
    )


async def delete_conversation(db: AsyncSession, conversation_id: str) -> bool:
    conv = await db.scalar(select(ChatConversation).where(ChatConversation.id == conversation_id))
    if conv is None:
        return False
    await db.delete(conv)
    await db.commit()
    return True
