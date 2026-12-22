"""Evidence-grounded NETSORA diagnostics. Advisory only; never executes device actions."""
from __future__ import annotations
from typing import Any

ENGINE_VERSION = "0.1.0"

def _number(value: Any):
    try:
        number = float(value)
        return number if number == number and abs(number) != float("inf") else None
    except (TypeError, ValueError):
        return None

def diagnose(snapshot: dict) -> dict:
    """Return explainable findings from supplied observations; missing data stays unknown."""
    if not isinstance(snapshot, dict):
        raise ValueError("A JSON object snapshot is required.")
    devices = snapshot.get("devices", [])
    if not isinstance(devices, list) or len(devices) > 2000:
        raise ValueError("devices must be a list containing at most 2000 records.")
    metrics = snapshot.get("metrics", {})
    if not isinstance(metrics, dict):
        raise ValueError("metrics must be an object.")
    findings = []
    known = 0
    for row in devices:
        if not isinstance(row, dict):
            continue
        ip = str(row.get("ip", "")).strip()
        status = str(row.get("status", row.get("reachability", ""))).strip().lower()
        evidence = row.get("evidence", [])
        if not isinstance(evidence, list):
            evidence = []
        vendor = str(row.get("vendor", "")).strip()
        model = str(row.get("model", "")).strip()
        device_type = str(row.get("type", "")).strip()
        latency_device = _number(row.get("ping_latency_ms", row.get("latency_ms")))
        source = str(row.get("source", row.get("protocol", ""))).strip()
        if status in ("غير متصل", "offline", "down", "unreachable", "لم يرد على icmp"):
            known += 1
            findings.append({
                "id": "device_unreachable", "severity": "warning",
                "title": "جهاز لا يستجيب للفحص",
                "asset": ip or "جهاز غير محدد", "confidence": 0.55,
                "observed_facts": ["حالة عدم استجابة واردة في بيانات الفحص."],
                "possible_causes": ["انقطاع الطاقة أو الكابل أو Wi-Fi", "تغير عنوان IP", "حجب ICMP أو قيود جدار الحماية"],
                "safe_checks": ["تحقق من الطاقة والارتباط بالسويتش أو نقطة الوصول.", "اختبر خدمة الجهاز أو بوابته من نفس VLAN."],
                "caveat": "عدم استجابة ICMP لا يثبت أن الجهاز متوقف."
            })
        elif status in ("متصل", "online", "up", "reachable", "يستجيب", "responding"):
            known += 1
        if latency_device is not None:
            known += 1
            if latency_device >= 150:
                findings.append({
                    "id": "device_high_latency", "severity": "warning",
                    "title": "زمن استجابة مرتفع لجهاز محدد",
                    "asset": ip or "جهاز غير محدد", "confidence": 0.82,
                    "observed_facts": [f"Ping latency: {latency_device:g} ms."]
                        + ([f"الشركة: {vendor}"] if vendor else [])
                        + ([f"الموديل: {model}"] if model else [])
                        + ([f"النوع: {device_type}"] if device_type else [])
                        + ([f"مصدر السجل: {source}"] if source else []),
                    "possible_causes": ["ازدحام أو ضعف في المسار المحلي", "إشارة Wi-Fi ضعيفة أو تداخل", "حمل مرتفع على الجهاز أو الوصلة"],
                    "safe_checks": ["قارن Ping إلى البوابة من نفس VLAN.", "كرر القياس عبر Ethernet إن أمكن.", "راجع أخطاء المنفذ وإشارة Wi-Fi عند توفر القياسات."],
                    "caveat": "قراءة واحدة لا تحدد موضع التأخير؛ قارن عدة نقاط وقياسات زمنية."
                })
        port_state = str(row.get("port_status", row.get("interface_status", ""))).strip().lower()
        if port_state in ("down", "disabled", "غير متصل", "متوقف"):
            known += 1
            findings.append({
                "id": "interface_down", "severity": "warning",
                "title": "واجهة أو منفذ مسجل كمتوقف",
                "asset": ip or "جهاز غير محدد", "confidence": 0.78,
                "observed_facts": [f"Port/interface status: {port_state}"]
                    + ([f"الواجهة: {row.get('interface')}"] if row.get("interface") else []),
                "possible_causes": ["الكابل مفصول أو الطرف الآخر متوقف", "المنفذ معطل إدارياً", "مشكلة تفاوض أو طاقة PoE"],
                "safe_checks": ["تحقق بصرياً من الكابل ومؤشرات المنفذ.", "راجع حالة الطرف المقابل وسجل التغييرات قبل أي تعديل."],
                "caveat": "قد تكون الحالة تخص واجهة غير مستخدمة؛ يلزم معرفة دور المنفذ."
            })
    latency = _number(metrics.get("latency_ms"))
    loss = _number(metrics.get("packet_loss_percent"))
    download = _number(metrics.get("download_mbps"))
    upload = _number(metrics.get("upload_mbps"))
    if loss is not None and loss >= 5:
        known += 1
        findings.append({
            "id": "packet_loss", "severity": "critical" if loss >= 20 else "warning",
            "title": "فقد في حزم الشبكة", "confidence": 0.9,
            "observed_facts": [f"Packet loss reported: {loss:g}%."],
            "possible_causes": ["ازدحام أو أخطاء في الوصلة", "تداخل لاسلكي أو ضعف إشارة", "مشكلات في المسار أو مزود الخدمة"],
            "safe_checks": ["أعد القياس إلى البوابة ثم إلى وجهة خارجية.", "قارن القياس عبر Ethernet وWi-Fi.", "افحص عدادات أخطاء المنافذ عند توفرها."],
            "caveat": "يلزم تكرار القياس وتحديد نقطة الاختبار قبل تحديد مصدر الفقد."
        })
    if latency is not None and latency >= 150:
        known += 1
        findings.append({
            "id": "high_latency", "severity": "warning", "title": "زمن استجابة مرتفع",
            "confidence": 0.82,
            "observed_facts": [f"Latency reported: {latency:g} ms."],
            "possible_causes": ["ازدحام في الوصلة أو طابور QoS", "مسار بعيد أو متغير", "ضعف اتصال لاسلكي"],
            "safe_checks": ["قارن زمن الاستجابة للبوابة المحلية ووجهة الإنترنت.", "كرر الاختبار في أوقات مختلفة."],
            "caveat": "لا يمكن نسبة التأخير للراوتر أو مزود الخدمة دون قياسات متعددة النقاط."
        })
    if download is not None and download < 10:
        known += 1
        findings.append({
            "id": "low_download", "severity": "warning", "title": "سرعة تنزيل منخفضة في الاختبار",
            "confidence": 0.7,
            "observed_facts": [f"Download reported: {download:g} Mbps."],
            "possible_causes": ["ازدحام أو تفاوض سرعة الوصلة", "ضعف Wi-Fi أو حمل الجهاز", "قيود خادم الاختبار أو المسار"],
            "safe_checks": ["أعد الاختبار سلكياً وبخادم قريب.", "قارن سرعة منفذ WAN/LAN وعدادات الواجهة إن توفرت."],
            "caveat": "الاختبار يقيس الجهاز والمسار والخادم معاً، وليس سعة الاشتراك وحدها."
        })
    summary = ("لم تظهر مشكلة مؤكدة ضمن البيانات المتاحة." if not findings
               else f"تم العثور على {len(findings)} مؤشر/مؤشرات تحتاج مراجعة.")
    return {
        "engine": "NETSORA Evidence Diagnostics",
        "engine_version": ENGINE_VERSION,
        "mode": "local_rules_advisory",
        "summary": summary,
        "findings": findings,
        "evidence_count": known,
        "data_quality": "limited" if known == 0 else "observed",
        "limitations": [
            "النتيجة مبنية فقط على البيانات المرسلة؛ لا يوجد اتصال مباشر إضافي بالأجهزة في هذا الطلب.",
            "لا يتم تنفيذ أي تغيير أو أمر على الشبكة.",
            "يلزم ربط نموذج لغوي عبر خادم آمن بمفتاح محفوظ خارج التطبيق لإضافة شرح توليدي متقدم."
        ],
        "requires_human_approval_for_changes": True,
        "actions_executed": 0
    }

def detect_anomalies(history: list[dict], min_samples: int = 5) -> dict:
    """Detect robust deviations from recent history; advisory, not predictive certainty."""
    if not isinstance(history, list) or len(history) > 5000:
        raise ValueError("history must be a list containing at most 5000 samples.")
    if not isinstance(min_samples, int) or min_samples < 5 or min_samples > 100:
        raise ValueError("min_samples must be an integer between 5 and 100.")
    fields = ("latency_ms", "packet_loss_percent", "cpu_percent",
              "memory_used_percent", "download_mbps", "upload_mbps")
    observations = {field: [] for field in fields}
    for sample in history:
        if not isinstance(sample, dict):
            continue
        metrics = sample.get("metrics", sample)
        if not isinstance(metrics, dict):
            continue
        for field in fields:
            value = _number(metrics.get(field))
            if value is not None and value >= 0:
                observations[field].append(value)
    anomalies = []
    for field, values in observations.items():
        if len(values) < min_samples:
            continue
        baseline = values[:-1]
        current = values[-1]
        ordered = sorted(baseline)
        middle = len(ordered) // 2
        median = (ordered[middle] if len(ordered) % 2
                  else (ordered[middle - 1] + ordered[middle]) / 2)
        deviations = sorted(abs(value - median) for value in baseline)
        middle_dev = len(deviations) // 2
        mad = (deviations[middle_dev] if len(deviations) % 2
               else (deviations[middle_dev - 1] + deviations[middle_dev]) / 2)
        # Robust z-score; if the baseline is flat, require a meaningful
        # absolute movement instead of dividing by zero.
        delta = current - median
        robust_score = abs(0.6745 * delta / mad) if mad > 0 else None
        direction = "increase" if delta > 0 else "decrease"
        if robust_score is not None:
            flagged = robust_score >= 3.5
        else:
            threshold = max(abs(median) * 0.25, 1.0 if field in
                            ("latency_ms", "cpu_percent", "memory_used_percent",
                             "packet_loss_percent") else 5.0)
            flagged = abs(delta) >= threshold
        # For quality metrics, a sharp drop is also adverse.
        adverse = (field in ("download_mbps", "upload_mbps") and direction == "decrease")
        adverse = adverse or (field in ("latency_ms", "packet_loss_percent",
                                        "cpu_percent", "memory_used_percent")
                              and direction == "increase")
        if flagged and adverse:
            anomalies.append({
                "metric": field, "current": current, "baseline_median": median,
                "direction": direction,
                "robust_score": round(robust_score, 2) if robust_score is not None else None,
                "severity": "warning",
                "confidence": 0.75 if robust_score is not None else 0.6,
                "explanation": "القراءة الحالية ابتعدت عن خط الأساس التاريخي؛ يلزم التحقق من تكرارها ومصدر القياس."
            })
    return {
        "engine": "NETSORA Historical Anomaly Detection",
        "method": "median_mad_robust_deviation",
        "samples_received": len(history),
        "minimum_samples": min_samples,
        "anomalies": anomalies,
        "status": "anomaly_detected" if anomalies else "no_confirmed_anomaly",
        "advisory_only": True,
        "actions_executed": 0,
        "limitations": [
            "يلزم أن تكون نقاط القياس من المصدر نفسه وبالوحدة والفاصل الزمني نفسيهما.",
            "هذا كشف انحراف عن خط أساس وليس تنبؤاً مؤكداً بعطل مستقبلي.",
            "لا تُعتبر البيانات المفقودة صفراً."
        ]
    }
