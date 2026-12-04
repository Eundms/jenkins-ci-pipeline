pipeline {
    agent any
    options {
        disableConcurrentBuilds()
        skipDefaultCheckout()
        timeout(time: 35, unit: 'MINUTES')
    }
    parameters {
        choice(name: 'COMPONENTS', choices: ['both', 'web'], description: 'Components to deliver')
        choice(name: 'TARGET_ENV', choices: ['local', 'staging', 'seoul'], description: 'GitOps values to update')
        string(name: 'WEB_REF', defaultValue: 'HEAD', description: 'Web Git ref')
        string(name: 'API_REF', defaultValue: 'HEAD', description: 'API Git ref')
    }
    environment {
        DELIVERY_COMPONENTS = "${params.COMPONENTS == 'web' ? 'web' : 'web api'}"
        GIT_CONFIG_COUNT = "0"
        TARGET_ENV = "${params.TARGET_ENV ?: 'local'}"
        WEB_REF = "${params.WEB_REF ?: 'HEAD'}"
        API_REF = "${params.API_REF ?: 'HEAD'}"
    }
    stages {
        stage('Checkout and validate target') {
            steps {
                deleteDir()
                script {
                    if (env.TARGET_ENV in ['local', 'seoul']) {
                        withCredentials([sshUserPrivateKey(credentialsId: 'vvue-gitops-writer', keyFileVariable: 'GITOPS_KEY')]) {
                            sh 'sh "$VVUE_PIPELINE_DIR/scripts/github-local.sh" checkout'
                        }
                    }
                }
                sh '''
                    git clone --quiet -- "$VVUE_WEB_SOURCE" web
                    git clone --quiet -- "$VVUE_API_SOURCE" api
                    git -C web checkout --quiet --detach "$(git -C web rev-parse --verify --end-of-options "$WEB_REF^{commit}")"
                    git -C api checkout --quiet --detach "$(git -C api rev-parse --verify --end-of-options "$API_REF^{commit}")"
                    python3 "$VVUE_PIPELINE_DIR/scripts/values.py" plan
                '''
            }
        }
        stage('Regression tests') {
            parallel {
                stage('Web memory map') {
                    steps {
                        dir('web') {
                            sh '''
                                set -eu
                                npm ci --legacy-peer-deps
                                npx --no-install playwright install chromium
                                npm run harness
                            '''
                        }
                    }
                    post {
                        always {
                            archiveArtifacts artifacts: 'web/harness/harness-results/**/*.xml,web/harness/harness-results/**/*.png', allowEmptyArchive: true
                        }
                    }
                }
                stage('API integration tests') {
                    when { expression { env.DELIVERY_COMPONENTS.contains('api') } }
                    steps {
                        dir('api') { sh './gradlew --no-daemon test' }
                    }
                    post {
                        always {
                            archiveArtifacts artifacts: 'api/build/test-results/test/*.xml', allowEmptyArchive: true
                        }
                    }
                }
            }
        }
        stage('Build images') {
            steps {
                sh '''
                    set -eu
                    if [ "$DELIVERY_COMPONENTS" = "web api" ]; then (cd api && ./gradlew --no-daemon bootJar); fi
                    for component in $DELIVERY_COMPONENTS; do
                        revision=$(git -C "$component" rev-parse HEAD)
                        tag="vvue-ci-$component:$BUILD_NUMBER"
                        if [ "$component" = web ] && [ "$TARGET_ENV" = staging ]; then continue; fi
                        if [ "$TARGET_ENV" = seoul ]; then export DOCKER_DEFAULT_PLATFORM=linux/amd64; fi
                        docker build --label "org.opencontainers.image.revision=$revision" \
                            --label "io.vvue.build=$BUILD_TAG" -t "$tag" -f "$component/Dockerfile" "$component"
                    done
                '''
            }
        }
        stage('Push and resolve digests') {
            steps {
                script {
                    if (env.TARGET_ENV == 'staging') {
                        withCredentials([usernamePassword(credentialsId: 'vvue-harbor-publisher', usernameVariable: 'SOURCE_USER', passwordVariable: 'SOURCE_PASSWORD'),
                                         usernamePassword(credentialsId: 'vvue-staging-harbor-publisher', usernameVariable: 'DEST_USER', passwordVariable: 'DEST_PASSWORD')]) {
                            sh 'sh "$VVUE_PIPELINE_DIR/scripts/promote-web.sh"'
                        }
                    }
                }
                withCredentials([usernamePassword(credentialsId: env.TARGET_ENV == 'local' ? 'vvue-harbor-publisher' : "vvue-${env.TARGET_ENV}-harbor-publisher", usernameVariable: 'HARBOR_USERNAME', passwordVariable: 'HARBOR_PASSWORD')]) {
                    sh '''
                        set +x
                        set -eu
                        umask 077
                        temp=$(mktemp -d)
                        trap 'rm -rf "$temp"' EXIT
                        export REGCTL_CONFIG="$temp/registry.json"
                        for component in $DELIVERY_COMPONENTS; do
                            if [ "$TARGET_ENV" = staging ] && [ "$component" = web ]; then continue; fi
                            repository=$(cat "$component.repository")
                            registry=${repository%%/*}
                            if [ -n "${VVUE_HARBOR_CA:-}" ]; then
                                regctl registry set "$registry" --skip-check --cacert "$(cat "$VVUE_HARBOR_CA")"
                            fi
                            printf '%s' "$HARBOR_PASSWORD" | regctl registry login "$registry" --user "$HARBOR_USERNAME" --pass-stdin
                            revision=$(git -C "$component" rev-parse --short=12 HEAD)
                            reference="$repository:$revision-$BUILD_NUMBER"
                            docker save -o "$temp/$component.tar" "vvue-ci-$component:$BUILD_NUMBER"
                            attempt=1
                            until regctl image import "$reference" "$temp/$component.tar"; do
                                if [ "$attempt" -ge 3 ]; then exit 1; fi
                                sleep $((attempt * 10))
                                attempt=$((attempt + 1))
                            done
                            regctl image digest "$reference" > "$component.digest"
                            printf '%s @ %s\n' "$reference" "$(cat "$component.digest")"
                        done
                    '''
                }
            }
        }
        stage('Record desired state') {
            steps {
                sh 'python3 "$VVUE_PIPELINE_DIR/scripts/values.py" commit'
                script {
                    if (env.TARGET_ENV in ['local', 'seoul']) {
                        withCredentials([sshUserPrivateKey(credentialsId: 'vvue-gitops-writer', keyFileVariable: 'GITOPS_KEY')]) {
                            sh 'sh "$VVUE_PIPELINE_DIR/scripts/github-local.sh" push'
                        }
                    }
                }
            }
        }
    }
}
