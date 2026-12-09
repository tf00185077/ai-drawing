"""Variable substitution for migrated prompt recipe drafts."""

import re


def extract_variables(template: str) -> tuple[str, ...]:
    """
    從模板字串萃取變數名。
    範例: "1girl, {人物}, {風格}" -> ("人物", "風格")
    重複的變數只保留一次，順序依首次出現。
    """
    found = re.findall(r"\{(\w+)\}", template)
    seen: set[str] = set()
    result: list[str] = []
    for name in found:
        if name not in seen:
            seen.add(name)
            result.append(name)
    return tuple(result)


def apply_variables(template: str, variables: dict[str, str]) -> str:
    """
    將變數替換進模板。
    variables: {"人物": "sks", "風格": "anime"}
    未提供的變數以空字串取代。
    """
    result = template
    for key, value in variables.items():
        result = result.replace(f"{{{key}}}", str(value))
    result = re.sub(r"\{\w+\}", "", result)
    return result
