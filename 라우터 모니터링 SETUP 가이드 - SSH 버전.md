# 라우터 모니터링 SETUP 가이드 - SSH 버전

이 문서는 GNS3 가상 환경의 Cisco L3 스위치(또는 K9 IOS 지원 라우터)에 **안전한 암호화 접속 프로토콜인 SSH(버전 2)**를 구동하고, **가상 루프백(Loopback) 인터페이스**를 통한 접속과 **외부 Windows Host PC 연동**을 구현하기 위한 최종 가이드입니다.

---

## 📌 목차
1. [장비의 SSH 지원 여부 진단](#1-장비의-ssh-지원-여부-진단)
2. [GNS3 Cloud 브릿지 연동 구성 (GNS3 VM 환경)](#2-gns3-cloud-브릿지-연동-구성-gns3-vm-환경)
3. [L3 스위치 내부 네트워크 및 SSH 설정](#3-l3-스위치-내부-네트워크-및-ssh-설정)
4. [외부 Windows 호스트 PC 정적 경로 등록](#4-외부-windows-호스트-pc-정적-경로-등록)
5. [순수 Layer 2(L2) 스위치에서의 SSH 설정 가이드](#5-순수-layer-2l2-스위치에서의-ssh-설정-가이드)

---

## 1. 장비의 SSH 지원 여부 진단

스위치나 라우터 가상 이미지에서 SSH 서비스를 기동하기 위해 장비가 암호화 모듈을 담고 있는지 먼저 자가 검토합니다.

### 1-1. IOS 이미지명 내 `k9` 탑재 검증
콘솔 창에서 `show version` 명령어를 쳐서 사용 중인 시스템 이미지 파일 이름에 **`k9`**이 있는지 확인합니다.
- 예: `i86bi-linux-l2-adventerprisek9-15.1a.bin`
- 이름에 `k9`이 들어있으면 RSA 키 생성이 가능하며 **SSH를 완벽히 지원**합니다.

### 1-2. `crypto` 명령어 점검
전역 설정 모드(`configure terminal`)에 진입하여 `crypto ?`를 쳐봅니다.
- `crypto key ...` 목록이 잘 나타나면 **지원 장비**이며, `% Unrecognized command` 에러가 발생하면 암호화 기능이 제외된 이미지입니다.

---

## 2. GNS3 Cloud 브릿지 연동 구성 (GNS3 VM 환경)

외부 Windows PC와 GNS3 내부 가상 장비 간의 안정적인 양방향 통신(SSH 접속 및 핑)을 위해 `NAT` 노드 대신 **`Cloud`** 노드를 활용해 다이렉트 이더넷 브릿지를 구현합니다.

### ① Cloud 노드 배치
* GNS3 캔버스에 **Cloud** 노드를 끌어다 놓고, 연동 서버 질문 창이 나오면 사용 중인 IOU 스위치와 동일한 서버 환경인 **`GNS3 VM`**을 필히 지정하여 추가합니다.

### ② 케이블 가상 포트 바인딩 (VMnet8 NAT 활용)
* 케이블 연결 도구를 선택해 스위치 `IOU3`의 외부 관리 포트(예: `Ethernet 3/3`)와 Cloud 노드를 잇습니다.
* 포트 선택창이 뜰 때 반드시 **`eth0`** 포트를 골라 결속해 줍니다. 
*(※ GNS3 VM의 `eth0` 포트는 호스트 윈도우 PC의 가상 네트워크 카드인 `VMware Network Adapter VMnet8 (192.168.6.1)` 대역과 다이렉트로 연결되는 통로입니다.)*

### ⚠️ [중요] 중간에 다른 Cisco 스위치(IOU4 등)를 배치할 때의 조치
GNS3의 `Cloud` 노드와 관리 대상 스위치 중간에 또 다른 매니지드 스위치(`IOU4`)를 추가하는 경우, GNS3 Cloud의 루프백 신호로 인해 **스패닝 트리(STP) 차단 현상**이 발생하여 핑과 SSH가 모두 끊길 수 있습니다. 
이 경우 중간 스위치에서 아래 명령어를 반드시 입력해 주어야 합니다.
```text
IOU4# configure terminal
IOU4(config)# no spanning-tree vlan 1      # 스패닝 트리 강제 비활성화 (Bypass 처리)
IOU4(config)# interface range Ethernet 0/0 - 3
IOU4(config-if-range)# switchport mode access
IOU4(config-if-range)# switchport access vlan 1
IOU4(config-if-range)# spanning-tree portfast
IOU4(config-if-range)# no shutdown
IOU4(config-if-range)# end
```

---

## 3. L3 스위치 내부 네트워크 및 SSH 설정

스위치에 접속해 외부와 연결될 물리 인터페이스 IP, 절대 꺼지지 않는 가상 루프백 IP, OSPF 광고 및 SSH 서비스를 순서대로 설정합니다.

### ① 외부 연결 물리 포트 IP 설정 (DHCP 방식 활용)
VMware의 DHCP 데몬을 이용해 안전한 전용 IP 임대를 받도록 유도합니다.
```text
IOU3# configure terminal
IOU3(config)# interface Ethernet 3/3
IOU3(config-if)# no switchport                    # L2 포트를 라우팅이 가능한 L3 포트로 변환
IOU3(config-if)# ip address dhcp                  # VMware 내부 DHCP로부터 IP 수동 획득
IOU3(config-if)# no shutdown
IOU3(config-if)# exit
```
> [!TIP]
> IP를 자동으로 잘 받아왔는지 `show ip interface brief`로 확인합니다. `VMnet8` 대역에 맞춰 보통 **`192.168.6.130`**를 임대받게 됩니다. 통신을 고정하고 싶다면 이후 이 IP를 `ip address 192.168.6.130 255.255.255.0`와 같이 고정(Static) 주입하셔도 좋습니다.

### ② 루프백 인터페이스(Loopback 0) 구성
어떤 물리 케이블이 다운되어도 중단 없이 SSH 접속창을 지탱해 주는 가상 루프백 주소를 선언합니다.
```text
IOU3(config)# interface loopback 0
IOU3(config-if)# ip address 172.16.254.1 255.255.255.255   # 단일 호스트 마스크(/32)로 지정
IOU3(config-if)# exit
```
*(※ 만약 `10.10.10.0` 등 특정 대역이 이미 토폴로지 내에 사용되고 있다면, `192.168.254.254` 등 전체 가상망에서 사용하지 않고 있는 임의의 대역을 루프백 IP로 대체 지정해 주면 충돌 없이 안전합니다.)*

### ③ L3 라우팅 활성화 및 OSPF 동적 경로 광고
L3 스위치는 IP 라우팅 기능이 명시적으로 켜져야 서로 다른 세그먼트 간 중계를 수행합니다.
```text
IOU3(config)# ip routing                          # 스위치의 IP 라우팅 엔진 활성화 (핵심!)

IOU3(config)# router ospf 1
IOU3(config-router)# network 172.16.254.1 0.0.0.0 area 0   # 와일드카드 0.0.0.0으로 루프백만 정확히 OSPF 광고
IOU3(config-router)# exit
```

### ④ SSH 활성화 및 VTY 터미널 적용
```text
IOU3(config)# hostname IOU3
IOU3(config)# ip domain-name local.domain
IOU3(config)# crypto key generate rsa
How many bits in the modulus [512]: 1024           # 768비트 이상(보편적으로 1024 권장) 입력

IOU3(config)# ip ssh version 2                     # 보안이 강화된 SSHv2 강제
IOU3(config)# username admin privilege 15 password cisco # 관리자 즉시 집권 권한(Privilege 15) 로컬 계정 생성

IOU3(config)# line vty 0 4                         # 장비 지원 한계 내 VTY 라인 설정 (에러 방지를 위해 0 4 적용)
IOU3(config-line)# login local                     # 인증 시 내부 로컬 데이터베이스 조회 지정
IOU3(config-line)# transport input ssh             # 평문 전송인 Telnet은 완전 차단하고, SSH만 인바운드 허용
IOU3(config-line)# exit
IOU3(config)# end
IOU3# write memory
```

---

## 4. 외부 Windows 호스트 PC 정적 경로 등록

스위치 외부인 Windows PC에서는 가상의 내부 대역인 `172.16.254.1`에 대한 라우팅 이정표를 모르기 때문에, Windows 시스템에 정적 포워딩 게이트웨이를 아래와 같이 직접 주입해 주어야 합니다.

1. Windows 시작 메뉴에서 `명령 프롬프트(CMD)`를 검색합니다.
2. 우클릭 후 **`관리자 권한으로 실행`**을 클릭해 창을 엽니다.
3. 스위치가 할당받은 실제 매니지먼트 IP(예: `192.168.6.130`)를 목적지 게이트웨이로 설정하여 정적 라우팅을 등록합니다:

```cmd
# 기존 설정된 경로가 있다면 먼저 정리
route delete 172.16.254.1

# 루프백 목적지를 타겟팅하여 라우트 추가
route add 172.16.254.1 mask 255.255.255.255 192.168.6.130
```
> [!NOTE]
> 만약 윈도우 재부팅 후에도 계속 영구 적용되도록 하고 싶다면 `route -p add` 옵션을 사용하여 등록합니다.

---

## 5. 순수 Layer 2(L2) 스위치에서의 SSH 설정 가이드

실무 랩 환경이나 실제 토폴로지 상에서 라우팅 능력이 없는 순수 L2 스위치(예: Cisco Catalyst L2 계열)를 SSH 관리망에 연동할 때의 특화된 설계 및 설정 절차입니다.

### 5-1. 핵심 설계 차이점: SVI vs Loopback

| 구분 | L2 스위치 관리망 구성 | L3 스위치 / 라우터 관리망 구성 |
|---|---|---|
| **물리 포트 모드** | **`switchport`** (L2 액세스/트렁크 모드 필수) | **`no switchport`** (L3 Routed Port 변환 가능) |
| **관리 IP 부여 대상** | **SVI (`interface vlan 1`)** | **가상 인터페이스 (`interface loopback 0`)** |
| **루프백 생성 여부** | **비권장 / 사용 안 함** (라우팅 불가로 무의미) | **적극 권장 / 필수 표준** |
| **게이트웨이 선언** | **`ip default-gateway [게이트웨이IP]`** | **`ip route 0.0.0.0 0.0.0.0 [Next-hop]`** (정적 라우팅) |

> [!NOTE]
> **왜 L2 스위치는 가상 루프백(Loopback)을 쓰지 않나요?**
> 루프백 대역(`172.16.254.x`)으로 들어오는 패킷을 주변 장비들과 동적으로 광고(OSPF 등)해 주려면 라우팅 능력이 필수적입니다. L2 스위치는 단순 프레임 중계만 수행하므로 가상 루프백 대역을 외부 PC에 알릴 방법이 없습니다. 
> 대신 가상 인터페이스인 **`SVI (Vlan 1)` 자체가 장비 가동 중 절대 꺼지지 않는 상시 활성 루프백 역할을 대행**합니다.

---

### 5-2. L2 스위치 설정 명령어 구성

L2 스위치 콘솔 창에서 아래 순서대로 명령어를 적용합니다.

```text
L2-SW# configure terminal

# 1. 관리용 가상 인터페이스 SVI 활성화 및 IP 지정
L2-SW(config)# interface vlan 1
L2-SW(config-if)# ip address dhcp                    # DHCP로 자동 IP를 할당받거나
# L2-SW(config-if)# ip address 192.168.6.140 255.255.255.0  # 수동 지정 시
L2-SW(config-if)# no shutdown
L2-SW(config-if)# exit

# 2. 외부망(윈도우 PC 대역) 통신을 위한 기본 게이트웨이 지정 (필수 ★)
L2-SW(config)# ip default-gateway 192.168.6.1        # 윈도우 PC 가상 카드 IP 선언

# 3. 매니지먼트 물리 포트의 L2 모드 확인
L2-SW(config)# interface Ethernet 0/0                # Cloud / 관리 스위치에 연결된 포트
L2-SW(config-if)# switchport mode access
L2-SW(config-if)# switchport access vlan 1
L2-SW(config-if)# no shutdown
L2-SW(config-if)# exit

# 4. SSH v2 서비스 및 VTY 라인 암호화 개방
L2-SW(config)# hostname L2-SW
L2-SW(config)# ip domain-name local.domain
L2-SW(config)# crypto key generate rsa
How many bits in the modulus [512]: 1024

L2-SW(config)# ip ssh version 2
L2-SW(config)# username admin privilege 15 password cisco

L2-SW(config)# line vty 0 4
L2-SW(config-line)# login local
L2-SW(config-line)# transport input ssh
L2-SW(config-line)# end
L2-SW# write memory
```
