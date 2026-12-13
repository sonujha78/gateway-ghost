import http from 'k6/http';
import { sleep } from 'k6';

export const options = {
  vus: 10,
  duration: '3m',
  thresholds: { http_req_failed: ['rate<0.001'] },
};

export default function () {
  http.get('http://localhost:8080/readyz');
  sleep(4.75 + Math.random() * 0.3); // pauses close to uvicorn's 5s keep-alive
}
