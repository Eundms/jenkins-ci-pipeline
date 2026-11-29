# VVUE Jenkins CI

루트 Jenkinsfile을 사용하는 Pipeline 작업이 지정한 소스 리비전을 체크아웃하고 API의 Gradle 테스트와 bootJar, 웹 컨테이너의 TypeScript 검사를 실행한다. Docker 이미지에 소스 커밋과 Jenkins 빌드 식별자를 기록한다.

TARGET_ENV는 GitOps 작업 트리의 apps/environments/<환경>/values.yaml을 선택한다. 웹과 API의 image.repository를 이 파일에서 읽고 Harbor에 push한 뒤 두 digest를 확인한다. 두 이미지가 모두 준비되면 Helm 검증 후 대상 파일만 하나의 Git 커밋으로 기록한다.

에이전트에는 Git, Docker, JDK 21, Helm, regctl, Python 3 및 PyYAML이 필요하다. VVUE_WEB_SOURCE와 VVUE_API_SOURCE는 Git 저장소, VVUE_PIPELINE_DIR과 VVUE_GITOPS_DIR은 신뢰된 로컬 작업 트리 경로다. Jenkins 사용자명/비밀번호 자격 증명 vvue-harbor-publisher를 사용하고 전용 CA가 필요하면 VVUE_HARBOR_CA로 공개 인증서 경로를 지정한다.

로컬 배포 작업은 Jenkins SSH 자격 증명 vvue-gitops-writer로 GitHub master를 작업 공간에 복제하고, local values 커밋을 같은 브랜치에 fast-forward push한다. Argo CD는 GitHub에서 직접 동기화한다. 동시 변경으로 push가 거절되면 최신 master에서 작업을 다시 실행한다. 스테이징은 실제 레지스트리를 구성한 뒤 전용 브랜치에서 커밋을 생성하고 운영자의 승격 절차를 거친다.

웹은 Node 22 프로덕션 standalone 이미지로 배포한다. COMPONENTS=web은 API를 유지한다. local 작업이 만든 웹 다이제스트를 staging 작업이 원본 Harbor에서 대상 Harbor로 복사하고 일치 여부를 검사한다. 스테이징 에이전트는 원본 Harbor에 대한 읽기 권한과 인증서 신뢰가 필요하다. 원본 레지스트리가 localhost로 설정된 현재 로컬 구성에서는 로컬 Harbor에 도달할 수 있는 에이전트를 사용한다. NextAuth 주소와 지도 공개 키는 Pod 실행 시 Helm values로 주입한다.
