// ============================================
// MongoDB DDL Script
// Database: mindDB
// ============================================

// 데이터베이스 선택
use mindDB;

// ============================================
// 1. reports 컬렉션
// ============================================
// 컬렉션은 자동 생성되지만, 인덱스는 명시적으로 생성 필요

// reports 컬렉션 인덱스 생성
db.reports.createIndex(
    { "interviewId": 1 },
    { 
        name: "interview_unique",
        unique: true,
        background: true
    }
);

// reports 컬렉션 추가 인덱스
db.reports.createIndex(
    { "interviewId": 1 },
    { 
        name: "idx_interview_id",
        background: true
    }
);

db.reports.createIndex(
    { "status": 1 },
    { 
        name: "idx_status",
        background: true
    }
);

db.reports.createIndex(
    { "createdAt": -1 },
    { 
        name: "idx_created_at",
        background: true
    }
);

db.reports.createIndex(
    { "deletedAt": 1 },
    { 
        name: "idx_deleted_at",
        background: true,
        sparse: true
    }
);

db.reports.createIndex(
    { "progressStatus": 1 },
    { 
        name: "idx_progress_status",
        background: true
    }
);

// ============================================
// 2. heartbeats 컬렉션
// ============================================
// 복합 인덱스 생성
db.heartbeats.createIndex(
    { "interviewId": 1, "measuredAt": 1 },
    { 
        name: "interview_measured_idx",
        background: true
    }
);

db.heartbeats.createIndex(
    { "userId": 1, "measuredAt": -1 },
    { 
        name: "user_measured_idx",
        background: true
    }
);

// heartbeats 컬렉션 단일 인덱스
db.heartbeats.createIndex(
    { "interviewId": 1 },
    { 
        name: "idx_interview_id",
        background: true
    }
);

db.heartbeats.createIndex(
    { "measuredAt": 1 },
    { 
        name: "idx_measured_at",
        background: true
    }
);

db.heartbeats.createIndex(
    { "deviceUuid": 1 },
    { 
        name: "idx_device_uuid",
        background: true
    }
);

db.heartbeats.createIndex(
    { "status": 1 },
    { 
        name: "idx_status",
        background: true
    }
);

// ============================================
// 컬렉션 스키마 문서화 (참고용)
// ============================================

/*
// reports 컬렉션 스키마 구조
{
    "_id": ObjectId,                    // MongoDB 자동 생성 ID
    "reportId": String,                  // 리포트 ID (고유)
    "interviewId": Long,                 // 면접 ID (인덱스, 고유 제약)
    "progressStatus": String,            // 진행 상태 (CREATING, NOT_STARTED, IN_PROGRESS, COMPLETED, REPORTED, FAILED)
    "scores": Map<String, Integer>,      // 점수 맵
    "report": String,                    // 리포트 내용
    "qnaList": [                         // Q&A 리스트
        {
            "question": String,           // 일반 질문
            "relatedQuestion": String,   // 꼬리질문
            "answer": String,            // 답변
            "labels": [Integer]          // 평가 라벨 (2: 부정, 1: 긍정, 0: 중립)
        }
    ],
    "status": String,                    // 상태 (ACTIVE, INACTIVE, DELETED)
    "createdAt": Date,                   // 생성일시
    "deletedAt": Date                    // 삭제일시 (nullable)
}

// heartbeats 컬렉션 스키마 구조
{
    "_id": ObjectId,                     // MongoDB 자동 생성 ID
    "heartBeatId": String,               // 심박수 ID
    "interviewId": Long,                 // 면접 ID (인덱스)
    "deviceUuid": String,                // 갤럭시 워치 UUID
    "bpm": Integer,                      // 심박수 (BPM)
    "measuredAt": Date,                  // 측정 시간 (인덱스)
    "receivedAt": Date,                   // 수신 시간 (자동 설정)
    "status": String                      // 상태 ("NORMAL", "LOW", "HIGH")
}
*/





