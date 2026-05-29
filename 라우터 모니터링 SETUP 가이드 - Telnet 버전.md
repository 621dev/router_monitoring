# 라우터 모니터링 SETUP 가이드 - Telnet 버전

이 문서는 GNS3 가상 환경의 Cisco 라우터(R1)에 **Telnet**을 활성화하고, 외부의 Windows 호스트 PC와 연동하여 패킷 모니터링 랩(Lab) 환경을 구성하기 위한 전체 절차를 안내합니다.

---

## 📌 목차
1. [소프트웨어 요구사항 설치](#1-소프트웨어-요구사항-설치)
2. [GNS3 토폴로지 구성](#2-gns3-토폴로지-구성)
3. [라우터 및 장치별 Telnet 초기 설정](#3-라우터-및-장치별-telnet-초기-설정)
4. [프로젝트 설정 및 외부 통신 테스트](#4-프로젝트-설정-및-외부-통신-테스트)

---

## 1. 소프트웨어 요구사항 설치

### 1-1. Python (필수)
이 프로젝트의 실시간 캡처 스크립트(`capture_telnet.py`)는 Python 3 환경에서 실행됩니다.
* **설치**: https://www.python.org/ 에서 최신 Python 3 배포판을 다운로드하여 설치하거나, `winget install Python.Python.3` 명령으로 설치합니다.
* **Netmiko 라이브러리 설치**:
  네트워크 원격 제어를 위해 `netmiko` 패키지가 필요합니다.
  ```bash
  pip install netmiko
  ```

### 1-2. GNS3 & IOS 이미지
* **GNS3**: `Solar-PuTTY`, `Wireshark`가 포함된 GNS3 All-in-one 패키지를 권장 설치합니다.
* **IOS 이미지**: Dynamips 구동을 위한 `c3745-adventerprisek9-mz.124-25d.bin` (또는 유사한 Dynamips 지원 12.x 이미지)를 준비해 GNS3에 등록합니다.

---

## 2. GNS3 토폴로지 구성

```
PC1 (192.168.10.10) ──── SW ──── R1 (Fa0/0.10) ──── SW ──── PC4 (192.168.20.20)
                          │        Fa0/0.20
                          └─ Fa0/1 (192.168.15.100) ─── [Cloud / NAT] ─── (Windows Host PC)
```

1. **장치 드래그**: R1 (라우터), SW (Ethernet Switch), PC1 (VPCS), PC4 (VPCS), Cloud 노드를 드래그합니다.
2. **서버 선택**: Cloud 노드는 **`데스크탑(Local)`** 또는 **`GNS3 VM`** 중 현재 라우터(R1)가 실행 중인 서버와 동일한 서버를 선택하여 생성합니다.
3. **케이블 연결**:
   * PC1  ──── SW (포트 1 - Access VLAN 10)
   * PC4  ──── SW (포트 2 - Access VLAN 20)
   * R1 Fa0/0 ──── SW (포트 3 - dot1q Trunk)
   * R1 Fa0/1 ──── Cloud (호스트 PC 가상 카드 또는 NAT 인터페이스)

---

## 3. 라우터 및 장치별 Telnet 초기 설정

### 3-1. 라우터(R1) 설정
라우터에 전원을 켜고 콘솔을 열어 아래 명령어를 순서대로 입력합니다.

#### 기본 및 서브인터페이스 설정
```text
Router> enable
Router# configure terminal
Router(config)# hostname R1

# 관리 인터페이스 (Fa0/1) IP 설정
R1(config)# interface FastEthernet0/1
R1(config-if)# ip address 192.168.15.100 255.255.255.0
R1(config-if)# no shutdown
R1(config-if)# exit

# VLAN 라우팅 서브인터페이스 설정
R1(config)# interface FastEthernet0/0
R1(config-if)# no shutdown
R1(config-if)# exit

R1(config)# interface FastEthernet0/0.10
R1(config-subif)# encapsulation dot1Q 10
R1(config-subif)# ip address 192.168.10.1 255.255.255.0
R1(config-subif)# exit

R1(config)# interface FastEthernet0/0.20
R1(config-subif)# encapsulation dot1Q 20
R1(config-subif)# ip address 192.168.20.1 255.255.255.0
R1(config-subif)# exit
```

#### ★ Telnet 인증 설정
```text
R1(config)# enable password cisco
R1(config)# username admin privilege 15 password cisco
R1(config)# line vty 0 4
R1(config-line)# login local
R1(config-line)# transport input telnet               # 오직 Telnet 접속만 승인 및 활성화
R1(config-line)# exit
R1(config)# end
R1# write memory
```

---

### 3-2. VPCS 가상 PC IP 설정

* **PC1 설정**:
  ```text
  PC1> ip 192.168.10.10 192.168.10.1 24
  PC1> save
  ```
* **PC4 설정**:
  ```text
  PC4> ip 192.168.20.20 192.168.20.1 24
  PC4> save
  ```

---

## 4. 프로젝트 설정 및 외부 통신 테스트

### 4-1. 윈도우 PC(외부)에서 Telnet 연동 상태 테스트
1. Windows 검색창에 `Windows 기능 켜기/끄기` 검색 후 실행합니다.
2. **텔넷 클라이언트** 체크박스를 체크한 뒤 확인을 누릅니다.
3. Windows 명령 프롬프트(CMD)를 엽니다.
4. 아래 명령어를 실행하여 라우터의 관리 포트에 텔넷으로 접속을 시도합니다:
   ```bash
   telnet 192.168.15.100
   ```
5. `Username:` 및 `Password:` 입력창이 나오고 로그인(`admin` / `cisco`) 및 `R1#` 프롬프트가 정상적으로 진입되면 Telnet 환경이 올바르게 구성된 것입니다.

### 4-2. config_telnet.ini 설정 파일 구성
통신 확인이 끝나면 프로젝트 디렉토리 내 `config_telnet.ini` 파일을 아래와 같이 작성합니다.

```ini
[router]
host     = 192.168.15.100
port     = 23               # Telnet 기본 포트 23번 지정
username = admin
password = cisco
enable   = cisco

[capture]
src_ip   = 192.168.10.10
dst_ip   = 192.168.20.20
acl      = PING_DBG
wait_sec = 90

[output]
report   = packet_report.md
raw_file = debug_raw.txt
```
