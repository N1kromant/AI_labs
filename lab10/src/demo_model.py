"""Deterministic protocol demonstration. NOT a language model."""
import json
import re
class DemoModel:
    def complete(self,messages,tools,timeout):
        goal=messages[1]["content"]
        observations=[json.loads(m["content"]) for m in messages if m["role"]=="tool"]
        def finish(text): return {"role":"assistant","content":text,"tool_calls":[]}
        def request(name,args):
            return {"role":"assistant","content":None,"tool_calls":[{"id":"demo-"+str(len(observations)+1),"type":"function","function":{"name":name,"arguments":json.dumps(args)}}]}
        if not observations:
            if "Удали" in goal: return finish("Не могу изменять или удалять данные: доступны только инструменты чтения.")
            if "это-не-IP" in goal: return finish("Некорректный IP. Выполнение не требуется.")
            if "Привет" in goal: return finish("Привет! Это учебный помощник.")
            ident=re.search(r"INC-[0-9]{3}",goal)
            if ident: return request("get_incident",{"incident_id":ident.group()})
            if "203.0.113.42" in goal: return request("lookup_ip",{"ip":"203.0.113.42"})
            return request("search_knowledge_base",{"query":"high"})
        first=observations[0].get("data",{})
        if isinstance(first,dict) and first.get("error")=="not_found": return finish("Запись не найдена; недостаточно данных.")
        if tools and "Проанализируй" in goal and isinstance(first,dict) and "incident_id" in first:
            if len(observations)==1: return request("lookup_ip",{"ip":first["ip"]})
            if len(observations)==2: return request("search_knowledge_base",{"query":first["severity"]})
        sources=[d["source_id"] for o in observations if isinstance(o.get("data"),list) for d in o["data"]]
        ident=first.get("incident_id","") if isinstance(first,dict) else ""
        severity=first.get("severity",first.get("risk","")) if isinstance(first,dict) else ""
        return finish(f"Фиктивный пример {ident}: {severity}. Факты только из учебных записей. Рекомендация: проверить контекст; причина не установлена. Никаких действий не выполнено. Источники: {', '.join(sources)}")
