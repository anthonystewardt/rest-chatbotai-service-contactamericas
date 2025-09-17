from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from app.models.saldos import Saldos
from sqlmodel import Session, select
from app.database import get_session
router = APIRouter()
from fastapi import Depends
# get saldos
@router.get("/")
async def read_saldos(session: Session = Depends(get_session)):
    saldos = session.exec(select(Saldos)).all()
    return {"saldos": saldos}


# create saldo
@router.post("", response_model=Saldos)
def create_saldo(saldo: Saldos, session: Session = Depends(get_session)):
    # ✅ crear registro
    session.add(saldo)
    session.commit()
    session.refresh(saldo)
    return saldo

# get saldo by id
@router.get("/{saldo_id}")
async def read_saldo(saldo_id: int, session: Session = Depends(get_session)):
    saldo = session.exec(select(Saldos).where(Saldos.id == saldo_id)).first()
    if not saldo:
        return {"error": "Saldo not found"}
    return {"saldo": saldo}


# get saldo by dni number
@router.get("/dni/{dni_number}")
async def read_saldo_by_dni(dni_number: str, session: Session = Depends(get_session)):
    saldo = session.exec(select(Saldos).where(Saldos.dni_number == dni_number)).first()
    if not saldo:
        return {"error": "Saldo not found"}
    return {"saldo": saldo}