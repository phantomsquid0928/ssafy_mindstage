FROM eclipse-temurin:17-jre

WORKDIR /app

# Jenkins가 Sync 단계에서 /srv/app/backend/be/app.jar 로 복사해 둔 그 파일을
# 이미지 안으로 넣는다
COPY app.jar /app/app.jar

# 실행 시 사용할 스프링 프로필 (docker-compose에서 env로 override 가능)
ENV SPRING_PROFILES_ACTIVE=prod
ENV TZ=Asia/Seoul

EXPOSE 8080

ENTRYPOINT ["java", "-jar", "/app/app.jar"]
