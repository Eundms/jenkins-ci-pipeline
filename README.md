# VVUE Jenkins CI

루트 Jenkinsfile을 사용하는 Pipeline 작업이 지정한 소스 리비전을 체크아웃하고 API의 Gradle 테스트와 bootJar, 웹 컨테이너의 TypeScript 검사를 실행한다. Docker 이미지에 소스 커밋과 Jenkins 빌드 식별자를 기록한다.

TARGET_ENV는 GitOps 작업 트리의 apps/environments/<환경>/values.yaml을 선택한다. 웹과 API의 image.repository를 이 파일에서 읽고 Harbor에 push한 뒤 두 digest를 확인한다. 두 이미지가 모두 준비되면 Helm 검증 후 대상 파일만 하나의 Git 커밋으로 기록한다.

에이전트에는 Git, Docker, JDK 21, Helm, regctl, Python 3 및 PyYAML이 필요하다. VVUE_WEB_SOURCE와 VVUE_API_SOURCE는 Git 저장소, VVUE_PIPELINE_DIR과 VVUE_GITOPS_DIR은 신뢰된 로컬 작업 트리 경로다. Jenkins 사용자명/비밀번호 자격 증명 vvue-harbor-publisher를 사용하고 전용 CA가 필요하면 VVUE_HARBOR_CA로 공개 인증서 경로를 지정한다.

로컬 master 커밋은 인프라 저장소의 bootstrap/local-k3s/watch.sh가 내부 Git 미러로 발행하고 Argo CD가 동기화한다. 스테이징은 실제 레지스트리를 구성한 뒤 전용 브랜치에서 커밋을 생성하고 운영자의 승격 절차를 거친다.
