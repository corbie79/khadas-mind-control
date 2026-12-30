# Safety, warranty and liability notice

## 사용 전 확인

Khadas Mind Control은 독립적으로 개발한 비공식 도구입니다. Khadas, Intel, NVIDIA의 제품 또는 공인 지원 도구가 아닙니다. 제품명과 상표는 호환 대상 식별에만 사용하며 권리는 각 소유자에게 있습니다.

**사용자가 직접 판단해야 하는 사항**

- 먼저 `./mind --status`로 표시되는 장치와 값을 확인하세요. 센서, 버전 비교, 번역 및 장치 감지는 부정확하거나 오래된 정보를 표시할 수 있습니다. 판단이 불확실하면 변경을 취소하세요.
- 관리자 권한으로 프로그램 전체를 실행하지 마세요. 변경을 승인하기 전에 신뢰할 수 있는 소스인지, 실행 명령과 systemd 유닛이 의도한 동작을 하는지 확인하세요. CPU 전력 설정과 터보 부스트는 발열, 소비전력, 배터리 지속 시간과 안정성에 영향을 줍니다.
- PCIe ASPM 변경은 같은 링크의 여러 기능에 영향을 주며 전력 소모나 연결 안정성이 달라질 수 있습니다. 기존 설정을 기록하고 중요한 작업을 저장하세요. 오류 감소나 복구는 보장하지 않습니다.
- 절전 방지 서비스는 앱 종료 후와 재부팅 후에도 작동할 수 있습니다. 절전이 억제된 상태로 기기를 밀폐된 공간에 넣지 마세요. 이 서비스는 과열 방지, 안전 종료, 무정전 전원 또는 데이터 보호 장치로 사용할 수 없습니다.
- **펌웨어 작업은 기기를 부팅 불능 상태로 만들 수 있습니다.** 시스템과 중요 자료를 별도 매체에 백업하고 복구 키와 복구 수단을 준비하세요. 제조사 안내에 따라 모델, 보드, 패키지, 버전과 대상 USB를 직접 대조하세요. 안정적인 전원을 유지하세요. 파일이 의심스럽거나 지침과 다르면 진행하지 마세요.
- 앱의 ZIP 구조 검사와 복사본 대조는 펌웨어 서명, 출처, 호환성 또는 안전성을 보증하지 않습니다. 외부 서버의 파일과 안내는 예고 없이 바뀔 수 있습니다. 앱은 USB 준비까지만 수행합니다. 이후 부팅과 펌웨어 기록은 별도 절차입니다.

## 보증 및 책임의 한계

적용 법령이 허용하는 최대 범위에서 이 소프트웨어, 문서와 번역은 현재 상태 그대로 제공됩니다. 작성자, 기여자 및 배포자는 정확성, 호환성, 상품성, 특정 목적 적합성, 비침해성, 무중단 동작 또는 오류 없는 작동에 관해 명시적·묵시적 보증을 제공하지 않습니다. 지속적인 업데이트, 지원 또는 복구 서비스도 약속하지 않습니다.

사용자는 사용 여부와 변경 승인, 백업, 복구 준비를 스스로 결정하고 그에 따른 위험을 부담합니다. 적용 법령이 허용하는 최대 범위에서 작성자, 기여자 및 배포자는 사용 또는 사용 불능, 설정 변경, 외부 파일이나 펌웨어 작업으로 발생하는 직접·간접·부수적·특별·결과적 손해에 대해 책임을 부담하지 않습니다. 여기에는 하드웨어 고장, 데이터 손실, 부팅 실패, 업무 중단, 수익 손실, 수리 및 복구 비용이 포함됩니다. 법률상 배제하거나 제한할 수 없는 권리와 책임은 그대로 유지됩니다.

## English

Khadas Mind Control is an independent, unofficial utility. Khadas, Intel and NVIDIA do not sponsor or endorse this project. Product names identify compatible hardware. Trademarks belong to their respective owners.

**Before approving changes**

- Start with `./mind --status`. Device detection, sensor readings, translations and version comparisons can be inaccurate or stale. Cancel if uncertain.
- Run the application as an ordinary user. Review the source, commands and systemd unit before approving privileged operations. CPU power and turbo changes can affect heat, stability, energy use and battery life.
- Changing PCIe ASPM can affect every function on that link, including power use and connection stability. Record the original settings and save work first. Error reduction and recovery are not guaranteed.
- The sleep inhibitor can remain active after exit and across reboots. Do not enclose a running device where heat can accumulate. Do not rely on this utility for thermal protection, uninterrupted operation, shutdown or data protection.
- **Firmware operations can leave a device unbootable.** Back up the system and data separately. Have recovery keys and a recovery plan ready. Verify the model, board, package, version and USB target against the manufacturer's instructions. Maintain stable power. Stop if anything differs or cannot be verified.
- Archive structure checks and copy verification do not authenticate firmware or establish compatibility. Third-party files and instructions may change. The tool prepares USB media. Booting the media and flashing firmware are separate operations.

## Warranty and liability limits

To the fullest extent permitted by applicable law, the software, documentation and translations are provided **as is**. The authors, contributors and distributors disclaim express and implied warranties, including accuracy, compatibility, merchantability, fitness for a particular purpose, non-infringement and uninterrupted or error-free operation. No continuing updates, support or recovery services are promised.

You decide whether to use the tool, approve changes, back up data and prepare for recovery. You assume the associated risks. To the fullest extent permitted by applicable law, the authors, contributors and distributors disclaim liability for direct, indirect, incidental, special or consequential losses arising from use, inability to use, configuration changes, third-party files or firmware operations. These include hardware damage, lost data, boot failure, downtime, lost profits and repair or recovery costs. This notice preserves all rights and liabilities that applicable law does not allow anyone to exclude or limit.
