# ---------- 1단계: 빌드 단계 ----------
FROM eclipse-temurin:17-jdk AS builder

WORKDIR /app

# Gradle Wrapper / 설정 먼저 복사해서 의존성만 미리 땡겨오기 (캐시 최적화)
COPY gradlew gradlew
COPY gradle gradle
COPY build.gradle settings.gradle ./

# 의존성만 먼저 다운로드 (소스 전체 복사 전에 캐시 만들기)
RUN ./gradlew dependencies --no-daemon || true

# 애플리케이션 소스 전체 복사
COPY . .

# Spring Boot 실행 가능한 fat jar 생성
RUN ./gradlew clean bootJar --no-daemon

# ---------- 2단계: 런타임 단계 ----------
FROM eclipse-temurin:17-jre

WORKDIR /app

# 빌드된 jar만 복사해서 가볍게 실행
COPY --from=builder /app/build/libs/*.jar /app/app.jar

# 실행 시 사용할 스프링 프로필 (docker-compose에서 다시 override 가능)
ENV SPRING_PROFILES_ACTIVE=prod
ENV TZ=Asia/Seoul

EXPOSE 8080

ENTRYPOINT ["java", "-jar", "/app/app.jar"]
