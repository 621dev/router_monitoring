#!/usr/bin/env python3
# capture_telnet.py - Python & Netmiko 기반 Telnet 실시간 패킷 캡처 및 분석
import sys
import os
import re
import time
import configparser
from netmiko import ConnectHandler

def read_config(file_path):
    cfg = configparser.ConfigParser(inline_comment_prefixes=("#", ";"))
    # 공통 설정과 개별 장비 설정을 조합하여 순차 로드 (뒤에 로드된 파일이 덮어씀)
    cfg.read(["configs/config_common.ini", file_path], encoding="utf-8")
    return cfg

def parse_intf(text, name):
    info = {"mac": "?", "ip": "?", "encap": "?"}
    # Escape dots in name for regex
    name_esc = name.replace(".", "\\.")
    match_section = re.search(rf"({name_esc} is.*?)(?=\n[A-Za-z0-9]|\Z)", text, re.DOTALL)
    if match_section:
        t = match_section.group(1)
        mac_match = re.search(r"address is (\S+) \(bia", t)
        ip_match = re.search(r"Internet address is (\S+)", t)
        encap_match = re.search(r"Encapsulation (802\.1Q[^\n\r]+)", t)
        if mac_match: info["mac"] = mac_match.group(1)
        if ip_match: info["ip"] = ip_match.group(1)
        if encap_match: info["encap"] = encap_match.group(1).strip()
    return info

def main():
    config_file = "configs/devices/r1_telnet.ini"
    if len(sys.argv) > 1:
        config_file = sys.argv[1]
    print(f"[*] 설정 파일 로딩 중: {config_file}...")
    try:
        cfg = read_config(config_file)
    except Exception as e:
        print(f"[❌] 설정 파일 로드 실패: {e}")
        sys.exit(1)

    device = {
        "device_type": "cisco_ios_telnet",
        "host":        cfg["router"]["host"],
        "username":    cfg["router"]["username"],
        "password":    cfg["router"]["password"],
        "secret":      cfg["router"]["enable"],
        "port":        int(cfg["router"]["port"]),
        "timeout":     15,
    }

    default_src = cfg["capture"].get("src_ip", "").strip()
    default_dst = cfg["capture"].get("dst_ip", "").strip()

    if default_src.upper() == "ASK":
        default_src = ""
    if default_dst.upper() == "ASK":
        default_dst = ""

    print("\n[*] 캡처할 패킷의 IP 설정을 입력하세요. (엔터 입력 시 기본값 사용)")
    
    src_prompt = "  - 출발지(Source) IP"
    if default_src:
        src_prompt += f" [기본값: {default_src}]"
    src_prompt += ": "
    
    SRC_IP = input(src_prompt).strip()
    if not SRC_IP:
        if default_src:
            SRC_IP = default_src
        else:
            while not SRC_IP:
                SRC_IP = input("  - [!] 출발지 IP가 설정되지 않았습니다. 입력해주세요: ").strip()

    dst_prompt = "  - 목적지(Destination) IP"
    if default_dst:
        dst_prompt += f" [기본값: {default_dst}]"
    dst_prompt += ": "
    
    DST_IP = input(dst_prompt).strip()
    if not DST_IP:
        if default_dst:
            DST_IP = default_dst
        else:
            while not DST_IP:
                DST_IP = input("  - [!] 목적지 IP가 설정되지 않았습니다. 입력해주세요: ").strip()
    print()

    # ── 출력 디렉터리 및 동적 파일명 생성 ──────────────────
    output_dir = cfg["output"].get("output_dir", "outputs").strip()
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)

    config_basename = os.path.splitext(os.path.basename(config_file))[0]

    report_name = cfg["output"].get("report", "").strip()
    if not report_name or report_name in ("packet_report.md", "packet_report_iou4.md"):
        REPORT = os.path.join(output_dir, f"packet_report_{config_basename}.md")
    else:
        REPORT = os.path.join(output_dir, report_name)

    raw_file_name = cfg["output"].get("raw_file", "").strip()
    if not raw_file_name or raw_file_name in ("debug_raw.txt", "debug_raw_iou4.txt"):
        RAW_FILE = os.path.join(output_dir, f"debug_raw_{config_basename}.txt")
    else:
        RAW_FILE = os.path.join(output_dir, raw_file_name)

    ACL      = cfg["capture"]["acl"]
    WAIT_SEC = int(cfg["capture"]["wait_sec"])

    try:
        print(f"[+] {device['host']}:{device['port']} 로 텔넷 접속 시도 중...")
        with ConnectHandler(**device) as conn:
            print("[+] 로그인 완료")
            conn.enable()
            
            # 터미널 기본 버퍼 크기 해제
            conn.send_command("terminal length 0")
            conn.send_command("terminal monitor")

            # ── Process Switching 설정 ──────────────────────
            print("[*] Process switching 설정...")
            config_commands = [
                "no ip cef",
                "interface FastEthernet0/0.10",
                "no ip route-cache",
                "interface FastEthernet0/0.20",
                "no ip route-cache",
            ]
            conn.send_config_set(config_commands)

            # ── ACL 적용 ────────────────────────────────────
            print("[*] 캡처용 ACL 설정...")
            acl_commands = [
                f"no ip access-list extended {ACL}",
                f"ip access-list extended {ACL}",
                f"permit icmp host {SRC_IP} host {DST_IP}",
                f"permit icmp host {DST_IP} host {SRC_IP}",
            ]
            conn.send_config_set(acl_commands)

            # ── Debug 활성화 ────────────────────────────────
            print("[*] 디버깅 활성화...")
            conn.send_command("undebug all")
            conn.send_command(f"debug ip packet detail {ACL}")
            conn.send_command("debug ip icmp")
            print("[*] debug ip packet 활성화 완료")

            # ── 패킷 대기 및 라이브 수집 ────────────────────
            conn.clear_buffer()
            print("\n" + "="*50)
            print(f"[!] 준비 완료 - PC1({SRC_IP})에서 ping {DST_IP} 실행하세요")
            print(f"[!] {WAIT_SEC}초간 캡처합니다...")
            print("="*50 + "\n")

            debug_raw = ""
            start_time = time.time()
            while time.time() - start_time < WAIT_SEC:
                output = conn.read_channel()
                if output:
                    debug_raw += output
                    print(output, end="", flush=True)
                time.sleep(0.1)

            print("\n[*] 캡처 종료")
            conn.send_command("undebug all")

            # ── 추가 데이터 수집 ────────────────────────────
            print("[*] 인캡슐레이션 및 라우팅 데이터 수집 중...")
            arp_output = conn.send_command("show ip arp")
            route_output = conn.send_command("show ip route")
            intf10_output = conn.send_command("show interfaces FastEthernet0/0.10")
            intf20_output = conn.send_command("show interfaces FastEthernet0/0.20")
            clock_output = conn.send_command("show clock")
            
            # clock 결과 보정
            clock_cleaned = clock_output.strip().splitlines()[-1] if clock_output.strip() else "알 수 없음"

        # ── 원본 파일 저장 ──────────────────────────────
        with open(RAW_FILE, "w", encoding="utf-8") as rf:
            rf.write(debug_raw)
        print(f"[+] debug 원문 저장 -> {RAW_FILE}")

        # ── 데이터 파싱 ──────────────────────────────────
        packets = []
        lines = debug_raw.splitlines()
        for i, line in enumerate(lines):
            # routed via 패턴 필터링
            if (SRC_IP in line or DST_IP in line) and "routed via" in line:
                match1 = re.search(r"(\*\S+\s+\S+\s+[\d:.]+).*?s=(\S+) \(([^)]+)\).*?d=(\S+) \(([^)]+)\).*?routed via (\S+)", line)
                if match1:
                    pkt = {
                        "time": match1.group(1),
                        "src_ip": match1.group(2),
                        "in_intf": match1.group(3),
                        "dst_ip": match1.group(4),
                        "out_intf": match1.group(5),
                        "switched": match1.group(6),
                        "gateway": "?",
                        "length": "?",
                        "action": "?",
                        "icmp_type": None,
                        "icmp_code": None
                    }
                    # 다음 줄 g= 및 len 확인
                    if i + 1 < len(lines):
                        match2 = re.search(r"g=(\S+),\s*len (\d+),\s*(\w+)", lines[i+1])
                        if match2:
                            pkt["gateway"] = match2.group(1)
                            pkt["length"] = match2.group(2)
                            pkt["action"] = match2.group(3)
                    # 다다음 줄 ICMP type 확인
                    if i + 2 < len(lines):
                        match3 = re.search(r"ICMP type=(\d+), code=(\d+)", lines[i+2])
                        if match3:
                            pkt["icmp_type"] = match3.group(1)
                            pkt["icmp_code"] = match3.group(2)
                    packets.append(pkt)

        # ARP 테이블 파싱
        arp_table = {}
        for line in arp_output.splitlines():
            match = re.search(r"Internet\s+(\S+)\s+(\S+)\s+(\S+)\s+ARPA\s+(\S+)", line)
            if match:
                arp_table[match.group(1)] = {
                    "age": match.group(2),
                    "mac": match.group(3),
                    "intf": match.group(4)
                }

        # 인터페이스 속성 추출
        combined_intfs = intf10_output + "\n" + intf20_output
        i10 = parse_intf(combined_intfs, "FastEthernet0/0.10")
        i20 = parse_intf(combined_intfs, "FastEthernet0/0.20")
        
        pc1_mac = arp_table.get(SRC_IP, {}).get("mac", "?")
        pc4_mac = arp_table.get(DST_IP, {}).get("mac", "?")

        # ── 마크다운 보고서 생성 ────────────────────────
        report = []
        report.append("# R1 라우터 패킷 분석 보고서\n")
        report.append("> **수집 도구**: Python + Telnet (Netmiko 라이브 캡처)  ")
        report.append("> **라우팅 방식**: Process Switching (`debug ip packet detail`)  ")
        report.append("> 라우터에서 직접 수집한 실측 데이터를 기반으로 작성되었습니다.\n")
        report.append(f"| 수집 시각 | `{clock_cleaned}` |")
        report.append("|---|---|\n")
        report.append("---\n")

        # 1. 캡처 로그
        report.append("## 1. 실제 캡처된 패킷 로그 (debug ip packet)\n")
        report.append("```text")
        ping_lines = [l for l in lines if (SRC_IP in l or DST_IP in l)]
        if ping_lines:
            report.append("\n".join(ping_lines))
        else:
            report.append("(캡처된 패킷 없음)")
        report.append("```\n")

        # 2. 패킷별 분석
        report.append("## 2. 패킷별 상세 분석\n")
        icmp_names = {"8": "Echo Request", "0": "Echo Reply"}
        for idx, p in enumerate(packets):
            report.append(f"### 패킷 #{idx+1} - {p['time']}\n")
            report.append("| 필드 | 값 |")
            report.append("|---|---|")
            report.append(f"| 수신 인터페이스 | `{p['in_intf']}` |")
            report.append(f"| 송신 인터페이스 | `{p['out_intf']}` |")
            report.append(f"| 출발지 IP       | `{p['src_ip']}` |")
            report.append(f"| 목적지 IP       | `{p['dst_ip']}` |")
            report.append(f"| Next-hop        | `{p['gateway']}` |")
            report.append(f"| 패킷 크기       | `{p['length']} bytes` |")
            report.append(f"| 라우팅 방식     | `via {p['switched']}` |")
            report.append(f"| 처리 결과       | `{p['action']}` |")
            if p["icmp_type"] is not None:
                iname = icmp_names.get(p["icmp_type"], f"type={p['icmp_type']}")
                report.append(f"| ICMP | type=`{p['icmp_type']}`, code=`{p['icmp_code']}` ({iname}) |")
            report.append("")

        # 3. 인캡슐레이션
        report.append("## 3. 인캡슐레이션 정보 (실측)\n")
        report.append("| 인터페이스 | IP | MAC | 인캡슐레이션 |")
        report.append("|---|---|---|---|")
        report.append(f"| Fa0/0.10 | `{i10['ip']}` | `{i10['mac']}` | `{i10['encap']}` |")
        report.append(f"| Fa0/0.20 | `{i20['ip']}` | `{i20['mac']}` | `{i20['encap']}` |")
        report.append("")
        
        report.append("### 수신 프레임 (VLAN 10 -> R1)")
        report.append("```text")
        report.append(f"Dst MAC   : {i10['mac']}  (R1 Fa0/0.10)")
        report.append(f"Src MAC   : {pc1_mac}  (PC1, show ip arp)")
        report.append("802.1Q    : 0x8100  VID=10 (0x000A)")
        report.append("EtherType : 0x0800  (IPv4)")
        report.append("TTL       : 64  (라우터 도착 전)")
        report.append("ICMP      : type=8, code=0 (Echo Request)")
        report.append("```\n")
        
        report.append("### 송신 프레임 (R1 -> VLAN 20)")
        report.append("```text")
        report.append(f"Dst MAC   : {pc4_mac}  (192.168.20.20, show ip arp)")
        report.append(f"Src MAC   : {i20['mac']}  (R1 Fa0/0.20)")
        report.append("802.1Q    : 0x8100  VID=20 (0x0014)")
        report.append("EtherType : 0x0800  (IPv4)")
        report.append("TTL       : 63  (R1 통과 시 1 감소)")
        report.append("ICMP      : type=8, code=0 (Echo Request)")
        report.append("```\n")

        # 4. ARP
        report.append("## 4. ARP 테이블\n")
        report.append("| IP | MAC | Age | 인터페이스 |")
        report.append("|---|---|---|---|")
        for ip in sorted(arp_table.keys()):
            a = arp_table[ip]
            report.append(f"| `{ip}` | `{a['mac']}` | {a['age']} | `{a['intf']}` |")
        report.append("")

        # 5. 라우팅
        report.append("## 5. 라우팅 테이블 (show ip route)\n")
        report.append("```text\n" + route_output + "\n```\n")

        # 6. 원문
        report.append("## 6. debug ip packet 원문\n")
        report.append("```text\n" + debug_raw + "\n```")

        with open(REPORT, "w", encoding="utf-8") as fh:
            fh.write("\n".join(report))

        print(f"[+] 보고서 저장 완료 -> {REPORT}")
        print(f"[+] 캡처된 패킷 수: {len(packets)}")

    except Exception as e:
        print(f"[❌] 자동화 수행 중 에러 발생: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
