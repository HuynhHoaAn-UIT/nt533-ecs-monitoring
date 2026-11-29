import os
import time
import random
import uuid
from fastapi import FastAPI, Request, Response
from prometheus_client import Counter, Histogram, Gauge, generate_latest, CONTENT_TYPE_LATEST

SERVICE = os.getenv('SERVICE_NAME', 'auth').lower()
PORT = int(os.getenv('PORT', '8080'))
HOSTNAME = os.getenv('HOSTNAME', 'unknown')
app = FastAPI(title=f'NT533 {SERVICE} monitoring mock')
REQUESTS = Counter('nt533_http_requests_total','HTTP requests processed', ['service','method','route','status'])
LATENCY = Histogram('nt533_http_request_duration_seconds','HTTP request duration', ['service','route'], buckets=(.005,.01,.025,.05,.1,.25,.5,1,2,5,10))
FAILURES = Counter('nt533_business_failures_total','Simulated business failures', ['service'])
BUSINESS = Counter('nt533_business_operations_total','Simulated business operations', ['service','operation'])
INFLIGHT = Gauge('nt533_http_inflight','Active HTTP requests',['service'])

@app.middleware('http')
async def metrics_middleware(request:Request, call_next):
    path=request.url.path
    if path == '/metrics':
        return await call_next(request)
    start=time.perf_counter()
    INFLIGHT.labels(SERVICE).inc()
    status=500
    try:
        response=await call_next(request)
        status=response.status_code
        return response
    except Exception:
        raise
    finally:
        REQUESTS.labels(SERVICE,request.method,path,str(status)).inc()
        LATENCY.labels(SERVICE,path).observe(time.perf_counter()-start)
        INFLIGHT.labels(SERVICE).dec()

@app.get('/health')
def health():
    return {'status':'ok','service':SERVICE,'host':HOSTNAME}

@app.get('/metrics')
def metrics():
    return Response(generate_latest(),media_type=CONTENT_TYPE_LATEST)

@app.get('/')
def home():
    return {'service':SERVICE,'status':'running','hostname':HOSTNAME,'endpoints':['/health','/metrics','/simulate?delay_ms=100&fail_rate=0','/api/auth/login','/api/products','/api/orders','/api/payments']}

@app.get('/simulate')
def simulate(delay_ms:int=30, fail_rate:float=0.0):
    delay_ms=max(0,min(delay_ms,5000))
    fail_rate=max(0,min(fail_rate,1))
    time.sleep(delay_ms/1000)
    if random.random()<fail_rate:
        FAILURES.labels(SERVICE).inc()
        return Response(content='{"error":"simulated failure"}',status_code=500,media_type='application/json')
    BUSINESS.labels(SERVICE,'simulation').inc()
    return {'ok':True,'service':SERVICE,'duration_ms':delay_ms}

@app.post('/api/auth/login')
def login():
    BUSINESS.labels(SERVICE,'login').inc()
    return {'token':'demo-'+uuid.uuid4().hex[:12],'demo':True}

@app.get('/api/products')
def products():
    BUSINESS.labels(SERVICE,'list_products').inc()
    return {'products':[{'id':1,'name':'Demo product','price':125000}], 'demo':True}

@app.post('/api/orders')
def order():
    BUSINESS.labels(SERVICE,'create_order').inc()
    return {'orderId':'order-'+uuid.uuid4().hex[:8], 'status':'CREATED', 'demo':True}

@app.post('/api/payments')
def payment():
    BUSINESS.labels(SERVICE,'create_payment').inc()
    return {'paymentId':'pay-'+uuid.uuid4().hex[:8], 'status':'SUCCEEDED', 'demo':True}

if __name__=='__main__':
    import uvicorn
    uvicorn.run(app, host='0.0.0.0',port=PORT)
