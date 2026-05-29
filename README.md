# GNS3 Cisco 패킷 자동 캡처 및 분석 (100% Python/Netmiko 이원화 구성)

이 프로젝트는 GNS3 가상 랩 환경의 Cisco 장비(라우터/스위치)에서 송수신되는 패킷 흐름을 실시간으로 수집하고, 분석하여 마크다운 보고서(`packet_report.md`)로 자동 변환하는 네트워크 자동화 툴킷입니다.

기존의 Perl 의존성을 완전히 제거하고, **모든 자동화 로직을 현대적인 Python(Netmiko 라이브러리)으로 100% 통일**하였습니다. 사용자는 추가적인 툴 설치 없이 Python 환경만으로 **Telnet 버전**과 **SSH 버전**을 각각 독립적으로 손쉽게 실습할 수 있습니다.

---

## 📂 프로젝트 파일 구성

### 1. 자동화 핵심 Python 소스 코드
* **`capture_telnet.py`**: Netmiko `cisco_ios_telnet`을 기반으로 하는 실시간 Telnet 디버그 패킷 수집기 및 파싱 자동화 엔진.
* **`capture_ssh.py`**: Netmiko `cisco_ios`를 기반으로 하는 실시간 SSHv2 디버그 패킷 수집기 및 파싱 자동화 엔진.

### 2. 설정 파일 격리 폴더 (`configs/`)
* **`configs/config_common.ini`**: 모든 장비 모니터링 시 공통 적용되는 캡처용 ACL 이름 및 시간(`wait_sec`), 그리고 분석서가 저장될 공통 출력 디렉터리(`outputs`) 정보를 관리합니다.
* **`configs/devices/`**: 각 장비별 고유 접속 프로필을 정의하는 폴더입니다.
  * `r1_telnet.ini`: R1 라우터 접속용 Telnet 프로필 (기본 포트: `23`).
  * `iou3_ssh.ini`: IOU3 L3 스위치 접속용 SSH 프로필 (기본 포트: `22`).
  * `iou4_ssh.ini`: IOU4 L3 스위치 접속용 SSH 프로필 (관리 포트: `22`, 별도 패스워드 대응).

### 3. 패킷 분석 보고서 출력 폴더 (`outputs/` - 자동 생성됨)
스크립트를 실행하면 모니터링이 완료된 후, 루트 경로를 더럽히지 않고 설정에 맞춰 분석 리포트와 원본 로그가 격리 저장됩니다.
* `packet_report_<profile_basename>.md`: 파싱된 실측 마크다운 패킷 분석 보고서.
* `debug_raw_<profile_basename>.txt`: 디버깅 원본 텍스트 로그.

### 4. 가이드 문서 및 랩 매뉴얼
* **[SETUP 가이드 - Telnet 버전.md](file:///c:/router_monitoring/라우터%20모니터링%20SETUP%20가이드%20-%20Telnet%20버전.md)**: 기본 Dynamips 라우터 설정 및 Telnet VTY 개방 절차.
* **[자동화 가이드 - Telnet 버전.md](file:///c:/router_monitoring/라우터%20모니터링%20자동화%20가이드%20-%20Telnet%20버전.md)**: Python `capture_telnet.py` 동작 메커니즘 및 Process Switching CEF 비활성화 원리 분석.
* **[SETUP 가이드 - SSH 버전.md](file:///c:/router_monitoring/라우터%20모니터링%20SETUP%20가이드%20-%20SSH%20버전.md)**: K9 이미지 검증, GNS3 VM Cloud 브릿지 구성, 가상 Loopback 인터페이스 IP 생성 및 OSPF 광고, 윈도우 정적 경로 추가 가이드. (보충: 순수 L2 스위치용 SVI 및 `ip default-gateway` 설정법 포함)
* **[자동화 가이드 - SSH 버전.md](file:///c:/router_monitoring/라우터%20모니터링%20자동화%20가이드%20-%20SSH%20버전.md)**: Python `capture_ssh.py` 동작 원리 및 대표적인 SSH 3대 트러블슈팅(접속 거부, 도달 실패, 루프백 미수신, uBridge 소켓 끊김, STP 블로킹) 진단 해결표.

---

## 🚀 빠른 시작 가이드 (Quick Start)

### 1️⃣ Telnet 버전 구동
1. **[SETUP 가이드 - Telnet 버전]**을 참고하여 GNS3 라우터에 Telnet 인증 설정을 적용합니다.
2. `configs/devices/r1_telnet.ini` 파일의 `host` IP를 라우터의 관리 포트 IP로 변경합니다.
3. 윈도우 터미널에서 스크립트를 기동합니다:
   ```bash
   python capture_telnet.py configs/devices/r1_telnet.ini
   ```
4. 가상 PC1에서 핑을 전송하여 실시간 리포트(`outputs/packet_report_r1_telnet.md`) 생성을 확인합니다.

### 2️⃣ SSH 버전 구동
1. **[SETUP 가이드 - SSH 버전]**을 참고하여 스위치에 SSHv2 설정, Loopback IP 설정 및 윈도우 정적 경로를 선언합니다.
2. `configs/devices/iou3_ssh.ini` 또는 `iou4_ssh.ini` 파일의 `host` IP를 스위치 주소에 맞춰 갱신합니다.
3. 윈도우 터미널에서 스크립트를 기동합니다:
   ```bash
   python capture_ssh.py configs/devices/iou4_ssh.ini
   ```
4. 가상 PC1에서 핑을 전송하여 암호화된 터널을 통해 실시간 리포트(`outputs/packet_report_iou4_ssh.md`)가 안전하게 발행되는지 확인합니다.

---

## 🛡️ 운영 시 주의사항
> [!WARNING]
> * 본 랩 환경의 모니터링 방식은 디버깅 패킷 수집을 유도하기 위해 CEF 기능(`no ip cef`)을 강제 중지합니다.
> * 이는 장비의 패킷 포워딩을 CPU에서 직접 수행하게 만드는 **Process Switching** 모드로 유도하므로, **실 상용 네트워크 장비에서는 부하로 인한 다운 위험이 있어 절대로 구동하시면 안 됩니다.** 반드시 가상 격리 실습망에서만 테스트하십시오.
