import http from 'k6/http';

export const options = {
  scenarios: {
    slow: {
      executor: 'constant-arrival-rate',
      rate: 5,
      timeUnit: '1s',
      duration: '1m30s',
      preAllocatedVUs: 30,
    },
  },
  thresholds: { http_req_failed: ['rate<0.001'] },
};

export default function () {
  http.get('http://localhost:8080/reports');
}
