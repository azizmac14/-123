from __future__ import annotations

import re


HEADER_CELLS = {
    "позиция",
    "наименование",
    "название",
    "товар",
    "продукт",
    "количество",
    "кол во",
    "кол-во",
    "qty",
    "quantity",
    "шт",
}

CELL_SEPARATORS = ("\t", "|", ";")


def normalize_product_name(value: str) -> str:
    normalized = (value or "").strip().lower().replace("ё", "е")
    normalized = normalized.replace("+", " плюс ")
    normalized = normalized.replace("_", " ")
    normalized = normalized.replace("—", " ").replace("–", " ").replace("-", " ")
    normalized = re.sub(r"[\"'`«»()]+", " ", normalized)
    normalized = re.sub(r"\s+", " ", normalized)
    return normalized.strip()


def build_sale_alias_map(products: tuple[dict[str, object], ...]) -> dict[str, str]:
    alias_map: dict[str, str] = {}
    for product in products:
        code = str(product["code"])
        name = str(product["name"])
        aliases = {
            name,
            code,
            code.replace("_", " "),
            name.replace(" + ", "-"),
            name.replace(" + ", " "),
            name.replace(" + ", " плюс "),
        }

        for alias in aliases:
            normalized = normalize_product_name(alias)
            if normalized:
                alias_map[normalized] = code

    return alias_map


def looks_like_sales_table(text: str | None, products: tuple[dict[str, object], ...]) -> bool:
    if not text or not text.strip():
        return False

    alias_map = build_sale_alias_map(products)
    normalized_text = normalize_product_name(text)
    has_product_hint = any(alias in normalized_text for alias in alias_map)
    if not has_product_hint:
        return False

    raw_text = text.strip()
    if any(separator in raw_text for separator in ("\n", "\t", "|", ";", ":")):
        return True

    return bool(re.search(r"\d+\s*$", raw_text))


def parse_sales_table(text: str, products: tuple[dict[str, object], ...]) -> dict[str, int]:
    if not text or not text.strip():
        raise ValueError("Таблица продаж пустая.")

    alias_map = build_sale_alias_map(products)
    quantities = {str(product["code"]): 0 for product in products}
    lines = [line.strip() for line in text.splitlines() if line.strip()]

    horizontal = _try_parse_horizontal_table(lines, alias_map)
    if horizontal is not None:
        quantities.update(horizontal)
        return quantities

    parsed_any = False
    invalid_lines: list[str] = []

    for line in lines:
        parsed_row = _parse_vertical_row(line, alias_map)
        if parsed_row is None:
            invalid_lines.append(line)
            continue

        parsed_any = True
        product_code, quantity = parsed_row
        quantities[product_code] += quantity

    if invalid_lines:
        preview = "\n".join(f"- {line}" for line in invalid_lines[:5])
        suffix = "\n- ..." if len(invalid_lines) > 5 else ""
        raise ValueError(
            "Не удалось разобрать некоторые строки таблицы:\n"
            f"{preview}{suffix}\n\n"
            "Проверьте названия позиций и количества."
        )

    if not parsed_any:
        raise ValueError(
            "Не удалось распознать таблицу продаж.\n"
            "Пример:\n"
            "Дубайский шоколад | 3\n"
            "Стандарт 0.3 | 5\n"
            "Банан 0.2 | 2"
        )

    return quantities


def _try_parse_horizontal_table(
    lines: list[str],
    alias_map: dict[str, str],
) -> dict[str, int] | None:
    if len(lines) < 2:
        return None

    for separator in CELL_SEPARATORS:
        header_cells = [cell.strip() for cell in lines[0].split(separator)]
        value_cells = [cell.strip() for cell in lines[1].split(separator)]
        if len(header_cells) != len(value_cells) or len(header_cells) < 2:
            continue

        start_index = 0
        if _is_header_cell(header_cells[0]) and _parse_quantity_cell(value_cells[0]) is None:
            start_index = 1

        parsed: dict[str, int] = {}
        has_any_product = False
        is_valid = True

        for index in range(start_index, len(header_cells)):
            name_cell = header_cells[index]
            quantity_cell = value_cells[index]
            if not name_cell and not quantity_cell:
                continue

            product_code = _resolve_product_code(name_cell, alias_map)
            quantity = _parse_quantity_cell(quantity_cell)
            if product_code is None or quantity is None:
                is_valid = False
                break

            has_any_product = True
            parsed[product_code] = parsed.get(product_code, 0) + quantity

        if is_valid and has_any_product:
            return parsed

    return None


def _parse_vertical_row(line: str, alias_map: dict[str, str]) -> tuple[str, int] | None:
    if _is_header_line(line):
        return None

    name_part: str | None = None
    quantity_part: str | None = None

    for separator in ("\t", "|", ";", ":"):
        if separator not in line:
            continue
        cells = [cell.strip() for cell in line.split(separator)]
        if len(cells) < 2:
            continue

        name_part = " ".join(cell for cell in cells[:-1] if cell)
        quantity_part = cells[-1]
        break

    if name_part is None or quantity_part is None:
        match = re.match(r"^(?P<name>.+?)\s+(?P<qty>\d+)\s*$", line)
        if match:
            name_part = match.group("name")
            quantity_part = match.group("qty")

    if not name_part or quantity_part is None:
        return None

    product_code = _resolve_product_code(name_part, alias_map)
    quantity = _parse_quantity_cell(quantity_part)
    if product_code is None or quantity is None:
        return None

    return product_code, quantity


def _resolve_product_code(raw_name: str, alias_map: dict[str, str]) -> str | None:
    cleaned_name = re.sub(r"^[\-\*\d\.\)\(]+\s*", "", raw_name or "").strip()
    normalized = normalize_product_name(cleaned_name)
    if not normalized:
        return None

    return alias_map.get(normalized)


def _parse_quantity_cell(raw_value: str) -> int | None:
    cleaned = (raw_value or "").strip().lower()
    cleaned = cleaned.replace("шт.", "").replace("шт", "").strip()
    if not re.fullmatch(r"\d+", cleaned):
        return None
    return int(cleaned)


def _is_header_line(line: str) -> bool:
    normalized = normalize_product_name(line)
    if not normalized:
        return True

    if normalized in HEADER_CELLS:
        return True

    cells = [normalize_product_name(cell) for cell in re.split(r"[\t|;:]", line) if cell.strip()]
    return bool(cells) and all(cell in HEADER_CELLS for cell in cells)


def _is_header_cell(cell: str) -> bool:
    return normalize_product_name(cell) in HEADER_CELLS
