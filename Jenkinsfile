pipeline {
    agent any
    options { skipDefaultCheckout(); disableConcurrentBuilds(); }
    parameters {
        string(name: 'SOURCE_REF', defaultValue: '', description: 'Référence Git, vide pour le SHA donné par le SCM multibranche')
        string(name: 'TC_HOST', defaultValue: '', description: 'Hôte des ports Docker si Jenkins est conteneurisé')
        string(name: 'SUBMISSION_ID', defaultValue: '', description: 'Identifiant de soumission pour la livraison')
        string(name: 'API_URL', defaultValue: '', description: 'URL de l’API dans le réseau privé du laboratoire')
        string(name: 'IMAGE_REPOSITORY', defaultValue: 'localhost:5500/code212-projets')
        string(name: 'REGISTRY_SCHEME', defaultValue: 'http')
        string(name: 'GITOPS_URL', defaultValue: '', description: 'URL SSH du dépôt de configuration')
        booleanParam(name: 'DELIVER', defaultValue: false, description: 'Active la livraison sur un agent configuré')
        booleanParam(name: 'REGISTRY_LOGIN', defaultValue: false)
    }
    stages {
        stage('Checkout et validation du SHA') {
            steps {
                checkout scm
                script {
                    if (params.SOURCE_REF) {
                        withEnv(["REQUESTED_REF=${params.SOURCE_REF}"]) {
                            sh 'git checkout --detach "$(git rev-parse --verify --end-of-options "$REQUESTED_REF^{commit}")"'
                        }
                    }
                    if (params.TC_HOST) { env.TESTCONTAINERS_HOST_OVERRIDE = params.TC_HOST }
                    env.REVISION = sh(script: 'git rev-parse HEAD', returnStdout: true).trim()
                }
                sh 'java -version && git show -s --format="%H %cI" HEAD'
                script {
                    if (params.DELIVER) {
                        sh 'scripts/ci-deliver validate'
                    }
                }
            }
        }
        stage('Maven · JUnit, PostgreSQL, Pact et SBOM') {
            steps {
                script {
                    int result = sh(script: 'scripts/mvn-java17 clean verify > maven.log 2>&1', returnStatus: true)
                    sh 'cat maven.log'
                    if (params.DELIVER) {
                        withEnv(["PASSED=${result == 0}"]) { sh 'scripts/ci-deliver build' }
                    }
                    if (result != 0) { error('Vérification Maven en échec. Livraison bloquée.') }
                }
            }
        }
        stage('Image OCI et preuve de provenance') {
            when { expression { params.DELIVER } }
            steps {
                script {
                    if (params.REGISTRY_LOGIN) {
                        withCredentials([usernamePassword(credentialsId: 'code212-registry',
                            usernameVariable: 'REGISTRY_USER', passwordVariable: 'REGISTRY_PASSWORD')]) {
                            sh 'scripts/ci-deliver image'
                        }
                    } else {
                        sh 'scripts/ci-deliver image'
                    }
                }
            }
        }
        stage('Approbation du digest') {
            when { beforeInput true; expression { params.DELIVER } }
            steps {
                script {
                    def digest = readFile('digest.txt').trim()
                    env.APPROVER = input message: "Approuver ${env.REVISION} / ${params.IMAGE_REPOSITORY}@${digest} ?",
                        submitter: 'code212-reviewers', submitterParameter: 'APPROVER'
                }
                script {
                    if (params.REGISTRY_LOGIN) {
                        withCredentials([usernamePassword(credentialsId: 'code212-registry',
                            usernameVariable: 'REGISTRY_USER', passwordVariable: 'REGISTRY_PASSWORD')]) {
                            sh 'scripts/ci-deliver approve'
                        }
                    } else {
                        sh 'scripts/ci-deliver approve'
                    }
                }
            }
        }
        stage('GitOps, recette et analyse') {
            when { expression { params.DELIVER } }
            steps {
                withCredentials([
                    sshUserPrivateKey(credentialsId: 'code212-gitops', keyFileVariable: 'GITOPS_KEY'),
                    file(credentialsId: 'code212-kubeconfig', variable: 'KUBECONFIG')
                ]) {
                    sh 'scripts/ci-deliver recipe'
                }
            }
        }
    }
    post {
        always {
            script {
                if (params.DELIVER && params.SUBMISSION_ID?.isInteger()) {
                    sh 'scripts/ci-deliver export || true'
                }
            }
            junit testResults: 'target/surefire-reports/TEST-*.xml,target/failsafe-reports/TEST-*.xml', allowEmptyResults: true
            archiveArtifacts artifacts: 'maven.log,target/pacts/*.json,target/classes/META-INF/sbom/application.cdx.json,provenance.json,digest.txt,recipe.json,actual-events.csv', allowEmptyArchive: true
        }
    }
}
