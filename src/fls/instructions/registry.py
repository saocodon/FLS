"""Basic mnemonic schema registry, used by parser, runtime help and renderer."""
from dataclasses import dataclass
import json
from importlib.resources import files


@dataclass(frozen=True, slots=True)
class BasicDefinition:
    mnemonic: str
    aliases: tuple[str, ...]
    operand_types: tuple[str, ...]
    control: str
    effect: str
    manual_section: str
    manual_page: int
    example: str
    expected: str

    @property
    def arity(self) -> int: return len(self.operand_types)


@dataclass(frozen=True, slots=True)
class InstructionMetadata:
    """Common registry shape for basic aliases and numeric SUB definitions.

    Missing source-derived values remain None/empty and keep the schema
    explicitly incomplete; consumers must never interpret them as a no-op.
    """
    identifier: str | int
    mnemonic: str
    aliases: tuple[str, ...]
    ordered_st: tuple[dict[str, str], ...]
    typed_operands: tuple[str, ...]
    profile_predicate: str | None
    effects: tuple[str, ...]
    w1_flags: tuple[str, ...]
    state_policy: str | None
    skip_policy: str | None
    reset_policy: str | None
    manual_section: str
    manual_pages: tuple[int, ...]
    fixture_ids: tuple[str, ...] = ()

    @property
    def complete(self) -> bool:
        return bool(self.ordered_st and self.manual_section and self.manual_pages and
                    self.typed_operands is not None and self.profile_predicate and
                    self.effects and self.w1_flags and self.state_policy and
                    self.skip_policy and self.reset_policy)


_rows = [
    ("RD", ("R",), ("bit-address",), "RD/ST0", "ST0 = bit value", "4.1.2", 210),
    ("RD.NOT", ("RN",), ("bit-address",), "RD.NOT/ST0", "ST0 = NOT bit", "4.1.3", 211),
    ("WRT", ("W",), ("bit-address",), "WRT/ST0", "ghi bit theo ST0", "4.1.4", 212),
    ("WRT.NOT", ("WN",), ("bit-address",), "ghi NOT ST0", "ghi NOT ST0", "4.1.5", 213),
    ("AND", ("A",), ("bit-address",), "AND/ST0", "ST0 = ST0 AND bit", "4.1.6", 214),
    ("AND.NOT", ("AN",), ("bit-address",), "AND.NOT/ST0", "ST0 = ST0 AND NOT bit", "4.1.7", 215),
    ("OR", ("O",), ("bit-address",), "OR/ST0", "ST0 = ST0 OR bit", "4.1.8", 216),
    ("OR.NOT", ("ON",), ("bit-address",), "OR.NOT/ST0", "ST0 = ST0 OR NOT bit", "4.1.9", 217),
    ("RD.STK", ("RS",), ("bit-address",), "RD.STK/ST0-ST8", "đọc contact và dịch stack", "4.1.10", 218),
    ("RD.NOT.STK", ("RNS",), ("bit-address",), "RD.NOT.STK/ST0-ST8", "đọc contact đảo và dịch stack", "4.1.11", 219),
    ("AND.STK", ("AS",), (), "AND.STK/ST0-ST8", "kết hợp stack AND", "4.1.12", 220),
    ("OR.STK", ("OS",), (), "OR.STK/ST0-ST8", "kết hợp stack OR", "4.1.13", 221),
    ("SET", (), ("bit-address",), "SET/ST0", "ST0 OR bit được ghi về địa chỉ", "4.1.14", 223),
    ("RST", (), ("bit-address",), "RST/ST0", "NOT ST0 AND bit được ghi về địa chỉ", "4.1.15", 224),
    ("RDPT", ("RPT",), ("bit-address",), "RDPT/ST0", "phát hiện chuyển OFF sang ON", "4.1.16", 225),
    ("ANDPT", ("APT",), ("bit-address",), "ANDPT/ST0", "AND với xung cạnh lên", "4.1.17", 227),
    ("ORPT", ("OPT",), ("bit-address",), "ORPT/ST0", "OR với xung cạnh lên", "4.1.18", 228),
    ("RDPT.STK", ("RPTS",), ("bit-address",), "RDPT.STK/ST0-ST8", "đọc cạnh lên vào stack", "4.1.19", 229),
    ("RDNT", ("RNT",), ("bit-address",), "RDNT/ST0", "phát hiện chuyển ON sang OFF", "4.1.20", 230),
    ("ANDNT", ("ANT",), ("bit-address",), "ANDNT/ST0", "AND với xung cạnh xuống", "4.1.21", 232),
    ("ORNT", ("ONT",), ("bit-address",), "ORNT/ST0", "OR với xung cạnh xuống", "4.1.22", 233),
    ("RDNT.STK", ("RNTS",), ("bit-address",), "RDNT.STK/ST0-ST8", "đọc cạnh xuống vào stack", "4.1.23", 234),
    ("PUSH", ("PS",), (), "PUSH/ST0-ST8", "đẩy trạng thái logic vào stack", "4.1.24", 235),
    ("POP", ("PP",), (), "POP/ST0-ST8", "lấy trạng thái logic khỏi stack", "4.1.24", 235),
]
BASIC_INSTRUCTIONS = {
    name: BasicDefinition(name, aliases, operands, control, effect, section, page,
                          f"{name} X0.0" if operands else name,
                          "Kết quả phụ thuộc ST0 và giá trị X0.0 hiện thời." if operands else "Thay đổi trạng thái stack theo ST0–ST8.")
    for name, aliases, operands, control, effect, section, page in _rows
}
BASIC_ALIASES = {alias: name for name, definition in BASIC_INSTRUCTIONS.items() for alias in definition.aliases}
BASIC_ARITY = {name: item.arity for name, item in BASIC_INSTRUCTIONS.items()}

_catalog_data = json.loads(files("fls.resources").joinpath("help/functional_catalog.json").read_text(encoding="utf-8"))
FUNCTIONAL_INSTRUCTIONS = {entry["sub"]: entry for entry in _catalog_data["entries"]}
_instruction_schemas = json.loads(files("fls.resources").joinpath(
    "help/instruction_schemas.json").read_text(encoding="utf-8"))
CNC_SCHEMAS = {entry["sub_id"]: entry for entry in _instruction_schemas["entries"]}
BASE_SUB_SCHEMAS = {entry["sub_id"]: entry
                    for entry in _instruction_schemas.get("base_sub_entries", ())}
EXTENDED_SUB_SCHEMAS = {entry["sub_id"]: entry
                        for entry in _instruction_schemas.get("extended_sub_entries", ())}
HIEN_FORM_SCHEMAS = tuple(_instruction_schemas.get("hien_forms", ()))
HIEN_SUB_SCHEMAS = {item["sub_id"]: item for item in HIEN_FORM_SCHEMAS if item["kind"] == "sub"}
HIEN_DIRECT_SCHEMAS = {item["mnemonic"]: item for item in HIEN_FORM_SCHEMAS if item["kind"] == "direct"}
# Runtime routing for the non-CNC forms represented in the real HIEN file.
# Values are canonical opcodes consumed by RuntimeSession._execute; a schema
# entry without a route must fail loudly rather than slipping through as NOP.
HIEN_RUNTIME_DISPATCH = {sub_id: schema["mnemonic"] for sub_id, schema in HIEN_SUB_SCHEMAS.items()}
HIEN_OPERAND_TYPE_RULES = _instruction_schemas.get("hien_operand_type_rules", {})
REQUIRED_CNC_SUBS = frozenset({41, 42, 50, 51, 52, 53, 63})
AXCTL_GROUPS = frozenset(CNC_SCHEMAS[53]["parameters"][0]["allowed_values"])
AXCTL_COMMANDS = frozenset(CNC_SCHEMAS[53]["parameters"][1]["command_values"])


def validate_cnc_schemas(schemas=CNC_SCHEMAS) -> None:
    """Fail registry initialization when any in-scope CNC contract is partial."""
    if set(schemas) != REQUIRED_CNC_SUBS:
        missing = sorted(REQUIRED_CNC_SUBS - set(schemas))
        extra = sorted(set(schemas) - REQUIRED_CNC_SUBS)
        raise ValueError(f"CNC schema inventory mismatch; missing={missing}, extra={extra}")
    required = {"mnemonic", "arity", "parameters", "ordered_st", "w1", "effects",
                "availability", "buffer_ranges", "manual"}
    for sub_id, schema in schemas.items():
        absent = required - schema.keys()
        if absent:
            raise ValueError(f"CNC SUB {sub_id} schema missing fields: {sorted(absent)}")
        if len(schema["parameters"]) != schema["arity"]:
            raise ValueError(f"CNC SUB {sub_id} schema parameter count does not match arity")
        if any(not parameter.get("name") or not parameter.get("type")
               for parameter in schema["parameters"]):
            raise ValueError(f"CNC SUB {sub_id} parameters need names and types")
        if sub_id == 53 and not schema["parameters"][1].get("command_values"):
            raise ValueError("AXCTL requires the manual command-code list")
        if (not schema["ordered_st"] or
                not schema["manual"].get("section", "").startswith("4.11.") or
                not schema["manual"].get("pages")):
            raise ValueError(f"CNC SUB {sub_id} needs ordered ST controls and manual pages")
        if any(not control.get("operation") or not control.get("pin") or
               not control.get("stack") for control in schema["ordered_st"]):
            raise ValueError(f"CNC SUB {sub_id} has an incomplete ordered ST control")
        if not schema["buffer_ranges"] or not schema["effects"]:
            raise ValueError(f"CNC SUB {sub_id} needs buffer and effect metadata")
        if ("present" not in schema["w1"] or
                not schema["availability"].get("pmc_variants") or
                not schema["availability"].get("manual_option_condition") or
                not schema["availability"].get("profile_predicate")):
            raise ValueError(f"CNC SUB {sub_id} needs explicit W1 and availability metadata")
        if schema["mnemonic"] != FUNCTIONAL_INSTRUCTIONS[sub_id]["name"]:
            raise ValueError(f"CNC SUB {sub_id} mnemonic disagrees with the manual catalog")


validate_cnc_schemas()


def validate_base_sub_schemas(schemas=BASE_SUB_SCHEMAS) -> None:
    """Validate detailed non-CNC/non-corpus schemas transcribed from Chapter 4."""
    required_ids = {3, 4, 7, 48, 57, 66, 70, 77}
    if set(schemas) != required_ids:
        raise ValueError(f"Base SUB schema inventory mismatch: {sorted(set(schemas) ^ required_ids)}")
    required = {"mnemonic", "aliases", "arity", "parameters", "ordered_st", "condition",
                "effects", "w1", "availability", "inactive_policy", "reset_policy", "manual"}
    for sub_id, schema in schemas.items():
        absent = required - schema.keys()
        if absent:
            raise ValueError(f"SUB {sub_id} schema missing fields: {sorted(absent)}")
        if not schema["mnemonic"] or schema["mnemonic"] != FUNCTIONAL_INSTRUCTIONS[sub_id]["name"]:
            raise ValueError(f"SUB {sub_id} mnemonic disagrees with the manual catalog")
        if any(not parameter.get("name") or not parameter.get("type")
               for parameter in schema["parameters"]):
            raise ValueError(f"SUB {sub_id} parameters need names and types")
        if (not schema["manual"].get("section") or not schema["manual"].get("pages") or
                not schema["condition"] or not schema["effects"] or
                not schema["availability"] or "present" not in schema["w1"]):
            raise ValueError(f"SUB {sub_id} schema lacks required manual behavior metadata")
        if any(not control.get("operation") or not control.get("pin") or
               not control.get("stack") for control in schema["ordered_st"]):
            raise ValueError(f"SUB {sub_id} has an incomplete ST control")


validate_base_sub_schemas()


def validate_extended_sub_schemas(schemas=EXTENDED_SUB_SCHEMAS) -> None:
    """Validate the table and signed-arithmetic variants transcribed from §§4.6/4.10."""
    required_ids = (set(range(200, 221)) | set(range(233, 265))
                    | set(range(265, 313)) | set(range(319, 346))
                    | {9, 10, 11, 19, 20, 21, 22, 26, 28, 29, 30, 33, 43, 44, 45, 47,
                       59, 60, 61, 62, 68, 69, 73, 74, 75, 76,
                       17, 18, 34, 35, 38, 39, 54, 55, 56, 221, 222, 223,
                       224, 225, 226, 227, 228, 229, 230, 231, 232, 313, 314, 315, 316, 317, 318})
    if set(schemas) != required_ids:
        raise ValueError(f"Extended SUB schema inventory mismatch: {sorted(set(schemas) ^ required_ids)}")
    required = {"mnemonic", "aliases", "arity", "parameters", "ordered_st", "condition",
                "effects", "w1", "availability", "inactive_policy", "reset_policy", "manual"}
    for sub_id, schema in schemas.items():
        absent = required - schema.keys()
        if absent:
            raise ValueError(f"SUB {sub_id} schema missing fields: {sorted(absent)}")
        if schema["mnemonic"] != FUNCTIONAL_INSTRUCTIONS[sub_id]["name"]:
            raise ValueError(f"SUB {sub_id} mnemonic disagrees with the manual catalog")
        if schema["arity"] != len(schema["parameters"]):
            raise ValueError(f"SUB {sub_id} parameter count disagrees with arity")
        if any(not parameter.get("name") or not parameter.get("type")
               for parameter in schema["parameters"]):
            raise ValueError(f"SUB {sub_id} parameters need names and types")
        manual_section = schema["manual"].get("section", "")
        if (not manual_section.startswith(("4.3.", "4.4.", "4.5.", "4.6.", "4.7.", "4.8.", "4.9.", "4.10.", "4.12.", "4.13."))
                or not schema["manual"].get("pages") or not schema["effects"]
                or not schema["condition"] or "present" not in schema["w1"]):
            raise ValueError(f"SUB {sub_id} lacks required signed arithmetic metadata")


validate_extended_sub_schemas()


def validate_hien_form_schemas(forms=HIEN_FORM_SCHEMAS) -> None:
    """Validate the exact corpus form inventory and operand/control contracts."""
    if len(forms) != 26:
        raise ValueError(f"HIEN requires 26 instruction-form schemas, found {len(forms)}")
    subs = [item["sub_id"] for item in forms if item.get("kind") == "sub"]
    directs = [item["mnemonic"] for item in forms if item.get("kind") == "direct"]
    if len(subs) != 24 or len(set(subs)) != 24 or set(subs) != {
            1, 2, 5, 6, 8, 14, 15, 16, 23, 24, 25, 27, 31, 32, 36, 37,
            40, 41, 51, 58, 64, 65, 71, 72}:
        raise ValueError("HIEN SUB schema inventory does not match the characterized corpus")
    if set(directs) != {"TMR", "DEC"}:
        raise ValueError("HIEN direct instruction schema inventory must contain TMR and DEC")
    for item in forms:
        required_help = {"condition", "effects", "availability", "inactive_policy",
                         "reset_policy", "example", "expected", "w1", "manual"}
        missing_help = required_help - item.keys()
        if missing_help:
            raise ValueError(f"HIEN form {item.get('mnemonic')} missing help fields: {sorted(missing_help)}")
        arity = item["arity"]
        minimum = arity.get("minimum") if isinstance(arity, dict) else arity
        maximum = arity.get("maximum") if isinstance(arity, dict) else arity
        fixed_arity = minimum - 1 if item.get("variable_rows") else minimum
        if (minimum is None or maximum is None or minimum < 0 or maximum < minimum or
                len(item["parameters"]) != fixed_arity or not item.get("mnemonic")):
            raise ValueError(f"Invalid operand schema for HIEN form {item.get('mnemonic')}")
        if not isinstance(item.get("control_pins_st3_to_st0"), list) or "present" not in item.get("w1", {}):
            raise ValueError(f"HIEN form {item.get('mnemonic')} needs control-pin and W1 metadata")
        if not item.get("manual", {}).get("section") or not item.get("manual", {}).get("pages"):
            raise ValueError(f"HIEN form {item.get('mnemonic')} needs manual citations")
        for parameter in item["parameters"]:
            if parameter.get("type") not in HIEN_OPERAND_TYPE_RULES:
                raise ValueError(f"HIEN form {item['mnemonic']} has no range rule for {parameter.get('type')}")
        if item.get("profile_address_policy") is None:
            raise ValueError(f"HIEN form {item['mnemonic']} needs PMC profile address policy")


validate_hien_form_schemas()
DEFERRED_SUBS = {sub for sub, entry in FUNCTIONAL_INSTRUCTIONS.items() if entry["classification"] == "Deferred CNC"}
LEGACY_NOP_SUBS = {sub for sub, entry in FUNCTIONAL_INSTRUCTIONS.items() if entry["classification"] == "Legacy NOP"}


def _build_instruction_metadata() -> dict[str | int, InstructionMetadata]:
    """Build one typed index; incomplete catalog rows stay visibly incomplete."""
    metadata: dict[str | int, InstructionMetadata] = {}
    for mnemonic, definition in BASIC_INSTRUCTIONS.items():
        metadata[mnemonic] = InstructionMetadata(
            mnemonic, mnemonic, definition.aliases,
            ({"operation": definition.control.split("/")[0],
              "pin": "ST0" if definition.operand_types else "ST0-ST8",
              "stack": definition.effect},),
            definition.operand_types, "active PMC basic instruction",
            (definition.effect,), ("no-dedicated-W1",),
            "edge state keyed by instruction" if "PT" in mnemonic or "NT" in mnemonic else "stateless",
            "execute when reached", "clear edge state on reset", definition.manual_section,
            (definition.manual_page,),
        )
    for sub_id, row in FUNCTIONAL_INSTRUCTIONS.items():
        schema = (CNC_SCHEMAS.get(sub_id) or HIEN_SUB_SCHEMAS.get(sub_id)
                  or BASE_SUB_SCHEMAS.get(sub_id) or EXTENDED_SUB_SCHEMAS.get(sub_id))
        transfer = TRANSFER_SCHEMAS.get(sub_id)
        ordered_st = schema.get("ordered_st", schema.get("control_pins_st3_to_st0", ())) if schema else ()
        availability = schema.get("availability", {}) if schema else {}
        effects = schema.get("effects", {}) if schema else {}
        w1 = schema.get("w1", {}) if schema else {}
        metadata[sub_id] = InstructionMetadata(
            sub_id, row["name"], (),
            tuple(ordered_st),
            tuple(parameter["type"] for parameter in schema["parameters"])
            if schema else transfer[1] if transfer else (),
            availability.get("profile_predicate", availability.get("profile")) if schema else None,
            tuple(effects) if isinstance(effects, dict) else tuple(effects),
            tuple(w1.keys()) if isinstance(w1, dict) else tuple(w1),
            "fixture/request state" if schema else None,
            "ACT=0 policy is instruction-specific" if schema else None,
            "instruction-specific reset policy" if schema else None,
            row["manual_section"], (row["manual_page"],),
        )
    return metadata


IMPLEMENTED_SUBS = {1, 2, 24, 41, 42, 53, 64, 70, 77}

# Parameter order and sizes from B-64513EN/01, 4.5.1–4.5.4.
TRANSFER_SCHEMAS = {
    55: ("CTRC", ("byte-address", "byte-address"), 2, 263),
    223: ("CTRD", ("byte-address", "byte-address"), 4, 265),
    56: ("CTRB", ("counter-number", "counter-preset"), None, 261),
    54: ("TMRC", ("timer-accuracy", "byte-address", "byte-address"), None, 248),
    221: ("TMRST", ("signed-or-address", "byte-address", "byte-address"), 4, 252),
    222: ("TMRSS", ("signed-or-address", "byte-address", "byte-address"), 4, 252),
    43: ("MOVB", ("byte-address", "byte-address"), 1, 269),
    44: ("MOVW", ("byte-address", "byte-address"), 2, 270),
    47: ("MOVD", ("byte-address", "byte-address"), 4, 271),
    45: ("MOVN", ("length", "byte-address", "byte-address"), None, 272),
    224: ("MOVBT", ("bit-count", "byte-address", "bit-position", "byte-address", "bit-position"), None, 286),
    18: ("XMOV", ("table-count", "byte-address", "byte-address", "byte-address"), None, 284),
    35: ("XMOVB", ("numeb-format", "byte-address", "byte-address", "byte-address", "byte-address"), None, 276),
    17: ("DSCH", ("table-count", "byte-address", "byte-address", "byte-address"), None, 299),
    34: ("DSCHB", ("fixed-width", "byte-address", "byte-address", "byte-address", "byte-address"), None, 296),
    11: ("PARI", ("byte-address",), 1, 358),
    33: ("SFT", ("byte-address",), 2, 360),
    8: ("MOVE", ("nibble", "nibble", "byte-address", "byte-address"), 1, 273),
    28: ("MOVOR", ("byte-address", "byte-address", "byte-address"), 1, 275),
    228: ("XCHGB", ("byte-address", "byte-address"), 1, 291),
    229: ("XCHGW", ("byte-address", "byte-address"), 2, 291),
    230: ("XCHGD", ("byte-address", "byte-address"), 4, 291),
    225: ("SETNB", ("count", "signed-or-address", "byte-address"), 1, 289),
    226: ("SETNW", ("count", "signed-or-address", "byte-address"), 2, 289),
    227: ("SETND", ("count", "signed-or-address", "byte-address"), 4, 289),
    231: ("SWAPW", ("count", "byte-address", "byte-address"), 2, 293),
    232: ("SWAPD", ("count", "byte-address", "byte-address"), 4, 293),
    40: ("NUMEB", ("numeb-format", "numeb-constant", "byte-address"), None, 457),
    25: ("DECB", ("numeb-format", "byte-address", "numeb-constant", "byte-address"), None, 433),
    23: ("NUME", ("bcd-constant", "byte-address"), None, 459),
    15: ("COMP", ("format01", "bcd-input", "byte-address"), None, 342),
    16: ("COIN", ("format01", "bcd-input", "byte-address"), None, 344),
    14: ("DCNV", ("byte-address", "byte-address"), None, 427),
    31: ("DCNVB", ("fixed-width", "byte-address", "byte-address"), None, 429),
    32: ("COMPB", ("legacy-format", "legacy-input", "byte-address"), None, 339),
    36: ("ADDB", ("legacy-format", "byte-address", "legacy-input", "byte-address"), None, 441),
    37: ("SUBB", ("legacy-format", "byte-address", "legacy-input", "byte-address"), None, 443),
    38: ("MULB", ("legacy-format", "byte-address", "legacy-input", "byte-address"), None, 445),
    39: ("DIVB", ("legacy-format", "byte-address", "legacy-input", "byte-address"), None, 447),
    19: ("ADD", ("format01", "byte-address", "bcd-input", "byte-address"), None, 449),
    20: ("SUB", ("format01", "byte-address", "bcd-input", "byte-address"), None, 451),
    21: ("MUL", ("format01", "byte-address", "bcd-input", "byte-address"), None, 453),
    22: ("DIV", ("format01", "byte-address", "bcd-input", "byte-address"), None, 455),
    26: ("ROTB", ("fixed-width", "byte-address", "byte-address", "byte-address", "byte-address"), None, 544),
    9: ("COM", ("zero",), None, 517),
    10: ("JMP", ("zero",), None, 521),
    29: ("COME", (), None, 519),
    30: ("JMPE", (), None, 523),
    68: ("JMPB", ("label-address",), None, 524),
    69: ("LBL", ("label-address",), None, 530),
    73: ("JMPC", ("label-address",), None, 526),
    74: ("CS", ("byte-address",), None, 537),
    75: ("CM", ("subprogram-address",), None, 538),
    76: ("CE", (), None, 539),
    59: ("EOR", ("legacy-format", "byte-address", "legacy-input", "byte-address"), None, 350),
    60: ("AND", ("legacy-format", "byte-address", "legacy-input", "byte-address"), None, 352),
    61: ("OR", ("legacy-format", "byte-address", "legacy-input", "byte-address"), None, 354),
    62: ("NOT", ("fixed-width", "byte-address", "byte-address"), None, 356),
    6: ("ROT", ("rot-count", "byte-address", "byte-address", "byte-address"), None, 541),
    41: ("DISPB", ("display-setting",), None, 483),
    42: ("EXIN", ("byte-address",), None, 494),
    53: ("AXCTL", ("axis-group", "byte-address"), None, 503),
    51: ("WINDR", ("byte-address",), None, 499),
    52: ("WINDW", ("byte-address",), None, 501),
    50: ("PSGNL", ("byte-address", "byte-address"), None, 512),
    63: ("PSGN2", ("byte-address",), None, 509),
    313: ("TBCDB", ("signed-or-address", "byte-address"), 1, 436),
    314: ("TBCDW", ("signed-or-address", "byte-address"), 2, 436),
    315: ("TBCDD", ("signed-or-address", "byte-address"), 4, 436),
    316: ("FBCDB", ("signed-or-address", "byte-address"), 1, 438),
    317: ("FBCDW", ("signed-or-address", "byte-address"), 2, 438),
    318: ("FBCDD", ("signed-or-address", "byte-address"), 4, 438),
}

# Chapter 4.6 signed table operations: one parameter block per decoded SUB.
for sub_id, (name, width) in {
    233: ("TBLRB", 1), 234: ("TBLRW", 2), 235: ("TBLRD", 4),
    237: ("TBLWB", 1), 238: ("TBLWW", 2), 239: ("TBLWD", 4),
}.items():
    if sub_id < 237:
        TRANSFER_SCHEMAS[sub_id] = (name, ("table-count", "byte-address", "table-index", "byte-address"), width, 302)
    else:
        TRANSFER_SCHEMAS[sub_id] = (name, ("table-count", "byte-address", "table-index", "signed-or-address"), width, 308)
TRANSFER_SCHEMAS[236] = ("TBLRN", ("table-count", "table-size", "byte-address", "table-index", "byte-address"), None, 305)
TRANSFER_SCHEMAS[240] = ("TBLWN", ("table-count", "table-size", "byte-address", "table-index", "table-data"), None, 311)
_table_widths = (("B", 1), ("W", 2), ("D", 4))
_table_predicates = (("SEQ", "eq"), ("SNE", "ne"), ("SGT", "gt"),
                     ("SLT", "lt"), ("SGE", "ge"), ("SLE", "le"))
for offset, (prefix, predicate) in enumerate(_table_predicates):
    for width_index, (suffix, width) in enumerate(_table_widths):
        sub_id = 241 + offset * 3 + width_index
        TRANSFER_SCHEMAS[sub_id] = (f"D{prefix}{suffix}",
            ("table-count", "byte-address", "table-index", "signed-or-address", "byte-address"), width, 314)
for sub_id, name, width in (
    (259, "DMAXB", 1), (260, "DMAXW", 2), (261, "DMAXD", 4),
    (262, "DMINB", 1), (263, "DMINW", 2), (264, "DMIND", 4),
):
    TRANSFER_SCHEMAS[sub_id] = (name,
        ("table-count", "byte-address", "table-index", "byte-address", "byte-address"), width, 318)
SIGNED_ARITHMETIC = {
    f"{family}{suffix}": (base + offset, width, operation)
    for family, base, operation in (("ADDS", 319, "add"), ("SUBS", 322, "subtract"), ("MULS", 325, "multiply"),
                                    ("DIVS", 328, "divide"), ("MODS", 331, "modulo"),
                                    ("INCS", 334, "increment"), ("DECS", 337, "decrement"),
                                    ("ABSS", 340, "absolute"), ("NEGS", 343, "negate"))
    for offset, (suffix, width) in enumerate((("B", 1), ("W", 2), ("D", 4)))
}
for name, (sub_id, width, _) in SIGNED_ARITHMETIC.items():
    operands = (("byte-address",) if 334 <= sub_id <= 339 else
                ("signed-or-address", "byte-address") if sub_id >= 340 else
                ("signed-or-address", "signed-or-address", "byte-address"))
    TRANSFER_SCHEMAS[sub_id] = (name, operands, width, 460 + ((sub_id - 319) // 3) * 2)
SIGNED_COMPARISONS = {
    f"{family}{suffix}": (base + offset, width, operation)
    for family, base, operation in (("EQ", 200, "eq"), ("NE", 203, "ne"), ("GT", 206, "gt"),
                                    ("LT", 209, "lt"), ("GE", 212, "ge"), ("LE", 215, "le"),
                                    ("RNG", 218, "range"))
    for offset, (suffix, width) in enumerate((("B", 1), ("W", 2), ("D", 4)))
}
for name, (sub_id, width, operation) in SIGNED_COMPARISONS.items():
    operands = ("signed-or-address",) * (3 if operation == "range" else 2)
    TRANSFER_SCHEMAS[sub_id] = (name, operands, width, 325 + ((sub_id - 200) // 3) * 2)
BITWISE_FUNCTIONS = {
    f"{family}{suffix}": (base + offset, width, operation)
    for family, base, operation in (("EOR", 265, "xor"), ("AND", 268, "and"),
                                    ("OR", 271, "or"), ("NOT", 274, "not"))
    for offset, (suffix, width) in enumerate((("B", 1), ("W", 2), ("D", 4)))
}
for name, (sub_id, width, operation) in BITWISE_FUNCTIONS.items():
    inputs = ("signed-or-address",) * (1 if operation == "not" else 2)
    TRANSFER_SCHEMAS[sub_id] = (name, (*inputs, "byte-address"), width, 362 + ((sub_id - 265) // 3) * 2)
for family, base, operation, page in (("SHL", 277, "shift-left", 373), ("SHR", 281, "shift-right", 379),
                                      ("ROL", 285, "rotate-left", 385), ("ROR", 289, "rotate-right", 391)):
    for offset, (suffix, width) in enumerate((("B", 1), ("W", 2), ("D", 4))):
        name, sub_id = family + suffix, base + offset
        BITWISE_FUNCTIONS[name] = (sub_id, width, operation)
        TRANSFER_SCHEMAS[sub_id] = (name, ("signed-or-address", "signed-or-address", "byte-address"), width, page)
for name, sub_id, operation, page in (("SHLN", 280, "shift-left", 376), ("SHRN", 284, "shift-right", 382),
                                       ("ROLN", 288, "rotate-left", 388), ("RORN", 292, "rotate-right", 394)):
    BITWISE_FUNCTIONS[name] = (sub_id, 4, operation)
    TRANSFER_SCHEMAS[sub_id] = (name, ("count", "byte-address", "signed-or-address", "byte-address"), 4, page)
BIT_POSITION_FUNCTIONS = {
    f"{family}{suffix}": (base + offset, width, operation)
    for family, base, operation in (("BSET", 293, "set"), ("BRST", 297, "reset"), ("BTST", 301, "test"))
    for offset, (suffix, width) in enumerate((("B", 1), ("W", 2), ("D", 4)))
}
for name, (sub_id, width, operation) in BIT_POSITION_FUNCTIONS.items():
    TRANSFER_SCHEMAS[sub_id] = (name, ("byte-address", "signed-or-address"), width,
                                {"set": 397, "reset": 403, "test": 407}[operation])
for name, sub_id, operation, page in (("BSETN", 296, "set", 399), ("BRSTN", 300, "reset", 405), ("BTSTN", 304, "test", 409)):
    BIT_POSITION_FUNCTIONS[name] = (sub_id, 4, operation)
    TRANSFER_SCHEMAS[sub_id] = (name, ("count", "byte-address", "signed-or-address"), 4, page)
BIT_SCAN_FUNCTIONS = {
    f"{family}{suffix}": (base + offset, width, operation)
    for family, base, operation in (("BPOS", 305, "search"), ("BCNT", 309, "count"))
    for offset, (suffix, width) in enumerate((("B", 1), ("W", 2), ("D", 4)))
}
for name, (sub_id, width, operation) in BIT_SCAN_FUNCTIONS.items():
    TRANSFER_SCHEMAS[sub_id] = (name, ("byte-address", "byte-address"), width, 412 if operation == "search" else 416)
for name, sub_id, operation, page in (("BPOSN", 308, "search", 414), ("BCNTN", 312, "count", 418)):
    BIT_SCAN_FUNCTIONS[name] = (sub_id, 4, operation)
    TRANSFER_SCHEMAS[sub_id] = (name, ("count", "byte-address", "byte-address"), 4, page)


INSTRUCTION_METADATA = _build_instruction_metadata()

# IDs in these families have executable schemas and manual-derived conformance cases.
IMPLEMENTED_SUBS.update({7, 11, 17, 18, 27, 33, 34, 35, 43, 44, 45, 47, 54, 55,
                         3, 4, 5, 6, 8, 14, 15, 16, 19, 20, 21, 22, 23, 25, 26, 28, 31, 32, 36, 37, 38, 39, 40,
                         48, 56, 57, 58, 59, 60, 61, 62, 221, 222, 223, 224, *range(225, 233), *range(200, 221), *range(233, 265),
                         50, 63,
                         9, 10, 29, 30,
                         65, 66, 68, 69, 71, 72, 73, 74, 75, 76,
                         *range(265, 313), *range(313, 319), *range(319, 346),
                         19, 20, 21, 22, 36, 37, 38, 39, 51, 52})

# CNC window instructions have explicit function-code dispatch, but remain
# partial until all Chapter 5 result/error/profile cases are independently verified.
RUNTIME_DISPATCH_SUBS = IMPLEMENTED_SUBS


def get_help(name: str) -> dict[str, object] | None:
    canonical = BASIC_ALIASES.get(name.upper(), name.upper())
    item = BASIC_INSTRUCTIONS.get(canonical)
    if item is None: return None
    return {"name": item.mnemonic, "aliases": item.aliases, "syntax": item.example,
            "condition": "Được xử lý theo điều kiện/luồng logic PMC tại vị trí lệnh.",
            "parameters": item.operand_types, "effect": item.effect, "w1_flags": "Không có W1 chức năng riêng.",
            "limits": "Địa chỉ bit phải thuộc profile đang chọn; bit từ 0 đến 7.",
            "example": item.example, "expected": item.expected,
            "manual_section": item.manual_section, "manual_page": item.manual_page}


def get_sub_help(sub_id: int) -> dict[str, object] | None:
    item = FUNCTIONAL_INSTRUCTIONS.get(sub_id)
    if item is None: return None
    support_status = ("deferred" if sub_id in DEFERRED_SUBS else
            "compatibility-nop" if sub_id in LEGACY_NOP_SUBS else
            "partially-implemented" if sub_id in {51, 52} else
            "implemented" if sub_id in IMPLEMENTED_SUBS else "not-yet-implemented")
    schema = (CNC_SCHEMAS.get(sub_id) or HIEN_SUB_SCHEMAS.get(sub_id)
              or BASE_SUB_SCHEMAS.get(sub_id) or EXTENDED_SUB_SCHEMAS.get(sub_id))
    return {**item, "schema": schema,
            "support_status": support_status,
            "schema_complete": (schema is not None or sub_id in TRANSFER_SCHEMAS)}


def get_direct_form_help(mnemonic: str) -> dict[str, object] | None:
    """Return the manual-linked schema for corpus direct forms such as TMR/DEC."""
    return HIEN_DIRECT_SCHEMAS.get(mnemonic.upper())


def resolve_hien_runtime_opcode(sub_id: int, parsed_opcode: str) -> str:
    """Resolve a corpus SUB through the same schema registry used by parsing/help."""
    opcode = HIEN_RUNTIME_DISPATCH.get(sub_id)
    if opcode is None:
        raise RuntimeError(f"HIEN SUB {sub_id} has no runtime handler")
    if parsed_opcode.upper() != opcode:
        raise RuntimeError(f"HIEN SUB {sub_id} parsed as {parsed_opcode}, expected {opcode}")
    return opcode
