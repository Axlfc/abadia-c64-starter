#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
from dataclasses import dataclass, asdict
from pathlib import Path


MEMORY_SIZE = 0x10000
INPUT_LOAD = 0x0100
OUTPUT_END = 0xBFFF
EXPECTED_OUTPUT_START = 0x0200
ROUTINE_ADDRESS = 0xEF0E
STAGE_EE00_ADDRESS = 0xEE00
STAGE_FE00_ADDRESS = 0xFE00


class Z80Error(RuntimeError):
    pass


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def signed8(value: int) -> int:
    return value - 0x100 if value & 0x80 else value


@dataclass
class RunStats:
    instructions: int = 0
    ldd_bytes: int = 0
    lddr_bytes: int = 0
    final_pc: int = 0
    final_hl: int = 0
    final_de: int = 0
    final_bc: int = 0
    final_sp: int = 0
    output_start: int = 0
    output_end: int = OUTPUT_END
    output_size: int = 0


class MiniZ80:
    """Intérprete mínimo para ejecutar literalmente la rutina &EF0E de LZ2PACKER."""

    def __init__(self, memory: bytearray) -> None:
        self.m = memory
        self.a = 0
        self.b = 0
        self.c = 0
        self.h = 0
        self.l = 0
        self.d = 0
        self.e = 0
        self.i = 0
        self.sp = 0
        self.pc = 0
        self.flag_c = False
        self.flag_z = False
        self.stats = RunStats()
        self.stopped = False

    @property
    def bc(self) -> int:
        return (self.b << 8) | self.c

    @bc.setter
    def bc(self, value: int) -> None:
        value &= 0xFFFF
        self.b = value >> 8
        self.c = value & 0xFF

    @property
    def de(self) -> int:
        return (self.d << 8) | self.e

    @de.setter
    def de(self, value: int) -> None:
        value &= 0xFFFF
        self.d = value >> 8
        self.e = value & 0xFF

    @property
    def hl(self) -> int:
        return (self.h << 8) | self.l

    @hl.setter
    def hl(self, value: int) -> None:
        value &= 0xFFFF
        self.h = value >> 8
        self.l = value & 0xFF

    def read8(self, address: int) -> int:
        return self.m[address & 0xFFFF]

    def write8(self, address: int, value: int) -> None:
        self.m[address & 0xFFFF] = value & 0xFF

    def fetch8(self) -> int:
        value = self.read8(self.pc)
        self.pc = (self.pc + 1) & 0xFFFF
        return value

    def fetch16(self) -> int:
        low = self.fetch8()
        high = self.fetch8()
        return low | (high << 8)

    def push16(self, value: int) -> None:
        self.sp = (self.sp - 1) & 0xFFFF
        self.write8(self.sp, (value >> 8) & 0xFF)
        self.sp = (self.sp - 1) & 0xFFFF
        self.write8(self.sp, value & 0xFF)

    def pop16(self) -> int:
        low = self.read8(self.sp)
        self.sp = (self.sp + 1) & 0xFFFF
        high = self.read8(self.sp)
        self.sp = (self.sp + 1) & 0xFFFF
        return low | (high << 8)

    def jr(self, condition: bool) -> None:
        displacement = signed8(self.fetch8())
        if condition:
            self.pc = (self.pc + displacement) & 0xFFFF

    def rra(self) -> None:
        old_carry = 1 if self.flag_c else 0
        new_carry = self.a & 1
        self.a = ((old_carry << 7) | (self.a >> 1)) & 0xFF
        self.flag_c = bool(new_carry)

    def rrca(self) -> None:
        new_carry = self.a & 1
        self.a = ((new_carry << 7) | (self.a >> 1)) & 0xFF
        self.flag_c = bool(new_carry)

    def and_a(self, value: int) -> None:
        self.a &= value
        self.a &= 0xFF
        self.flag_z = self.a == 0
        self.flag_c = False

    def add_a(self, value: int) -> None:
        result = self.a + value
        self.a = result & 0xFF
        self.flag_c = result > 0xFF
        self.flag_z = self.a == 0

    def cp(self, value: int) -> None:
        value &= 0xFF
        self.flag_z = self.a == value
        self.flag_c = self.a < value

    def bit(self, number: int, value: int) -> None:
        self.flag_z = (value & (1 << number)) == 0
        # BIT conserva C.

    def ldd_once(self) -> None:
        self.write8(self.de, self.read8(self.hl))
        self.hl = (self.hl - 1) & 0xFFFF
        self.de = (self.de - 1) & 0xFFFF
        self.bc = (self.bc - 1) & 0xFFFF
        # LDD conserva Z y C en el Z80.
        self.stats.ldd_bytes += 1

    def lddr(self) -> None:
        count = self.bc
        if count == 0:
            # En un Z80, BC=0 implica 65536 iteraciones.
            count = 0x10000
        for _ in range(count):
            self.write8(self.de, self.read8(self.hl))
            self.hl = (self.hl - 1) & 0xFFFF
            self.de = (self.de - 1) & 0xFFFF
            self.bc = (self.bc - 1) & 0xFFFF
        # LDDR conserva Z y C.
        self.stats.lddr_bytes += count

    def step(self) -> None:
        address = self.pc
        opcode = self.fetch8()
        self.stats.instructions += 1

        if opcode == 0x7E:          # LD A,(HL)
            self.a = self.read8(self.hl)
        elif opcode == 0x2B:        # DEC HL
            self.hl = (self.hl - 1) & 0xFFFF
        elif opcode == 0x47:        # LD B,A
            self.b = self.a
        elif opcode == 0x37:        # SCF
            self.flag_c = True
        elif opcode == 0x1F:        # RRA
            self.rra()
        elif opcode == 0x78:        # LD A,B
            self.a = self.b
        elif opcode == 0x38:        # JR C,e
            self.jr(self.flag_c)
        elif opcode == 0x20:        # JR NZ,e
            self.jr(not self.flag_z)
        elif opcode == 0x28:        # JR Z,e
            self.jr(self.flag_z)
        elif opcode == 0x18:        # JR e
            self.jr(True)
        elif opcode == 0xA7:        # AND A
            self.and_a(self.a)
        elif opcode == 0xC8:        # RET Z
            if self.flag_z:
                self.stopped = True
        elif opcode == 0x0F:        # RRCA
            self.rrca()
        elif opcode == 0xE6:        # AND n
            self.and_a(self.fetch8())
        elif opcode == 0xC6:        # ADD A,n
            self.add_a(self.fetch8())
        elif opcode == 0x81:        # ADD A,C
            self.add_a(self.c)
        elif opcode == 0x4F:        # LD C,A
            self.c = self.a
        elif opcode == 0xE5:        # PUSH HL
            self.push16(self.hl)
        elif opcode == 0xE1:        # POP HL
            self.hl = self.pop16()
        elif opcode == 0x6F:        # LD L,A
            self.l = self.a
        elif opcode == 0x60:        # LD H,B
            self.h = self.b
        elif opcode == 0x67:        # LD H,A
            self.h = self.a
        elif opcode == 0x68:        # LD L,B
            self.l = self.b
        elif opcode == 0x69:        # LD L,C
            self.l = self.c
        elif opcode == 0x46:        # LD B,(HL)
            self.b = self.read8(self.hl)
        elif opcode == 0x4E:        # LD C,(HL)
            self.c = self.read8(self.hl)
        elif opcode == 0x06:        # LD B,n
            self.b = self.fetch8()
        elif opcode == 0x01:        # LD BC,nn
            self.bc = self.fetch16()
        elif opcode == 0x04:        # INC B
            self.b = (self.b + 1) & 0xFF
            self.flag_z = self.b == 0
        elif opcode == 0x03:        # INC BC
            self.bc = (self.bc + 1) & 0xFFFF
        elif opcode == 0x23:        # INC HL
            self.hl = (self.hl + 1) & 0xFFFF
        elif opcode == 0x19:        # ADD HL,DE
            result = self.hl + self.de
            self.hl = result & 0xFFFF
            self.flag_c = result > 0xFFFF
        elif opcode == 0xAF:        # XOR A
            self.a = 0
            self.flag_z = True
            self.flag_c = False
        elif opcode == 0xFE:        # CP n
            self.cp(self.fetch8())
        elif opcode == 0xB9:        # CP C
            self.cp(self.c)
        elif opcode == 0xCB:
            cb = self.fetch8()
            if cb == 0x7F:          # BIT 7,A
                self.bit(7, self.a)
            elif cb == 0x77:        # BIT 6,A
                self.bit(6, self.a)
            elif cb == 0x6F:        # BIT 5,A
                self.bit(5, self.a)
            elif cb == 0x67:        # BIT 4,A
                self.bit(4, self.a)
            else:
                raise Z80Error(
                    f"Opcode CB no soportado 0x{cb:02X} en 0x{address:04X}"
                )
        elif opcode == 0xED:
            ed = self.fetch8()
            if ed == 0x47:          # LD I,A
                self.i = self.a
            elif ed == 0x57:        # LD A,I
                self.a = self.i
                self.flag_z = self.a == 0
                # C se conserva.
            elif ed == 0xA8:        # LDD
                self.ldd_once()
            elif ed == 0xB8:        # LDDR
                self.lddr()
            else:
                raise Z80Error(
                    f"Opcode ED no soportado 0x{ed:02X} en 0x{address:04X}"
                )
        else:
            raise Z80Error(
                f"Opcode no soportado 0x{opcode:02X} en 0x{address:04X}"
            )

    def run(self, max_instructions: int = 2_000_000) -> RunStats:
        while not self.stopped:
            if self.stats.instructions >= max_instructions:
                raise Z80Error("Se alcanzó el límite de instrucciones.")
            if not (0xEF0E <= self.pc <= 0xEF8E):
                raise Z80Error(
                    f"PC salió de la rutina LZ2: 0x{self.pc:04X}"
                )
            self.step()

        self.stats.final_pc = self.pc
        self.stats.final_hl = self.hl
        self.stats.final_de = self.de
        self.stats.final_bc = self.bc
        self.stats.final_sp = self.sp
        self.stats.output_start = (self.de + 1) & 0xFFFF
        self.stats.output_size = OUTPUT_END - self.stats.output_start + 1
        return self.stats


def apply_loader_patches(memory: bytearray, stage_ee00: bytes) -> None:
    memory[0x31C5] = 0x05
    memory[0x3250:0x3252] = bytes([0xCB, 0x32])
    memory[0x323C:0x323E] = bytes([0x51, 0x21])

    memory[0x32AB:0x32AB + 0x019B] = stage_ee00[:0x019B]
    memory[0x3EC6:0x3EC6 + 0x24] = stage_ee00[0x019B:0x019B + 0x24]


def compare_bytes(left: bytes, right: bytes, base: int) -> dict:
    size = min(len(left), len(right))
    differences = [i for i in range(size) if left[i] != right[i]]
    return {
        "same_size": len(left) == len(right),
        "left_size": len(left),
        "right_size": len(right),
        "different_bytes": len(differences) + abs(len(left) - len(right)),
        "first_differences": [
            {
                "address": f"0x{base + i:04X}",
                "left": f"0x{left[i]:02X}",
                "right": f"0x{right[i]:02X}",
            }
            for i in differences[:32]
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Ejecuta literalmente la rutina Z80 LZ2PACKER de &EF0E."
    )
    parser.add_argument(
        "--bin",
        dest="bin_path",
        type=Path,
        default=Path("build/amsdos/files/ABADIA64.BIN"),
    )
    parser.add_argument(
        "--stage-ee00",
        type=Path,
        default=Path("build/analysis/stage_ee00.bin"),
    )
    parser.add_argument(
        "--stage-fe00",
        type=Path,
        default=Path("build/analysis/stage_fe00.bin"),
    )
    parser.add_argument(
        "--reference",
        type=Path,
        default=Path("build/analysis/abadia_unpacked_0200_bfff_mame.bin"),
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("build/analysis/exact_unpack"),
    )
    args = parser.parse_args()

    for path in (args.bin_path, args.stage_ee00):
        if not path.is_file():
            parser.error(f"No existe: {path}")

    compressed = args.bin_path.read_bytes()
    stage_ee00 = args.stage_ee00.read_bytes()

    if len(stage_ee00) < 0x1BF:
        parser.error("stage_ee00.bin debe contener al menos 447 bytes.")
    if INPUT_LOAD + len(compressed) > STAGE_EE00_ADDRESS:
        parser.error("El BIN comprimido invade la rutina recolocada.")

    memory = bytearray(MEMORY_SIZE)
    memory[INPUT_LOAD:INPUT_LOAD + len(compressed)] = compressed
    memory[STAGE_EE00_ADDRESS:STAGE_EE00_ADDRESS + len(stage_ee00)] = stage_ee00

    if args.stage_fe00.is_file():
        stage_fe00 = args.stage_fe00.read_bytes()
        memory[STAGE_FE00_ADDRESS:STAGE_FE00_ADDRESS + len(stage_fe00)] = stage_fe00

    cpu = MiniZ80(memory)
    cpu.pc = ROUTINE_ADDRESS
    cpu.hl = INPUT_LOAD + len(compressed) - 1
    cpu.de = OUTPUT_END
    cpu.bc = len(compressed)
    cpu.sp = INPUT_LOAD

    stats = cpu.run()

    raw_memory = bytes(memory)
    raw_payload = raw_memory[EXPECTED_OUTPUT_START:OUTPUT_END + 1]

    apply_loader_patches(memory, stage_ee00)

    prepared_memory = bytes(memory)
    prepared_payload = prepared_memory[EXPECTED_OUTPUT_START:OUTPUT_END + 1]

    args.output.mkdir(parents=True, exist_ok=True)
    raw_path = args.output / "abadia_unpacked_raw_exact.bin"
    prepared_path = args.output / "abadia_unpacked_0200_bfff_exact.bin"
    ram_path = args.output / "cpc_ram_before_entry_exact.bin"
    report_path = args.output / "exact_unpack_report.json"

    raw_path.write_bytes(raw_payload)
    prepared_path.write_bytes(prepared_payload)
    ram_path.write_bytes(prepared_memory)

    report = {
        "input": str(args.bin_path),
        "input_size": len(compressed),
        "input_sha256": sha256(compressed),
        "stage_ee00_sha256": sha256(stage_ee00),
        "stats": asdict(stats),
        "outputs": {
            str(raw_path): {
                "size": len(raw_payload),
                "sha256": sha256(raw_payload),
            },
            str(prepared_path): {
                "size": len(prepared_payload),
                "sha256": sha256(prepared_payload),
            },
            str(ram_path): {
                "size": len(prepared_memory),
                "sha256": sha256(prepared_memory),
            },
        },
    }

    if args.reference.is_file():
        reference = args.reference.read_bytes()
        report["comparison_with_reference"] = compare_bytes(
            reference,
            prepared_payload,
            EXPECTED_OUTPUT_START,
        )

    report_path.write_text(
        json.dumps(report, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print("Rutina Z80 ejecutada literalmente")
    print(f"  Instrucciones       : {stats.instructions}")
    print(f"  Bytes LDD           : {stats.ldd_bytes}")
    print(f"  Bytes LDDR          : {stats.lddr_bytes}")
    print(f"  Inicio salida       : 0x{stats.output_start:04X}")
    print(f"  Final salida        : 0x{stats.output_end:04X}")
    print(f"  Tamaño salida       : {stats.output_size}")
    print(f"  HL final            : 0x{stats.final_hl:04X}")
    print(f"  DE final            : 0x{stats.final_de:04X}")
    print(f"  SP final            : 0x{stats.final_sp:04X}")
    print()
    print(f"Resultado preparado   : {prepared_path}")
    print(f"SHA256                : {sha256(prepared_payload)}")

    comparison = report.get("comparison_with_reference")
    if comparison:
        print()
        print("Comparación con MAME")
        print(f"  Bytes diferentes    : {comparison['different_bytes']}")
        for item in comparison["first_differences"][:8]:
            print(
                f"  {item['address']}: "
                f"MAME={item['left']} exacto={item['right']}"
            )

    print(f"Informe               : {report_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
