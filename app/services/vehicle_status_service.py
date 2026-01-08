from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, desc
from sqlalchemy.orm import selectinload
from decimal import Decimal
from datetime import datetime, timedelta, timezone

from app.core.exceptions import NotFoundException
from app.models.vehicle import Vehicle
from app.models.client import Client
from app.models.work_order import WorkOrder, WorkOrderItem
from app.models.user import User
from app.models.oil_change_reminder import OilChangeReminder, ReminderStatus


class VehicleStatusService:
    def __init__(self, db: AsyncSession):
        self.db = db
    
    async def search_vehicles_by_client(self, client_id: int, company_id: int) -> List[Vehicle]:
        """Search vehicles by client ID"""
        result = await self.db.execute(
            select(Vehicle)
            .options(selectinload(Vehicle.client))
            .where(
                Vehicle.client_id == client_id,
                Vehicle.company_id == company_id
            )
            .order_by(Vehicle.created_at.desc())
        )
        vehicles = result.scalars().all()
        
        # Get last service date for each vehicle
        for vehicle in vehicles:
            last_work_order = await self.db.execute(
                select(WorkOrder)
                .where(WorkOrder.vehicle_id == vehicle.id)
                .order_by(desc(WorkOrder.end_time))
                .limit(1)
            )
            last_wo = last_work_order.scalar_one_or_none()
            if last_wo and last_wo.end_time:
                vehicle._last_service_date = last_wo.end_time
            else:
                vehicle._last_service_date = None
        
        return vehicles
    
    async def search_vehicle_by_plate(self, license_plate: str, company_id: int) -> Optional[Vehicle]:
        """Search vehicle by license plate"""
        result = await self.db.execute(
            select(Vehicle)
            .options(selectinload(Vehicle.client))
            .where(
                Vehicle.license_plate == license_plate,
                Vehicle.company_id == company_id
            )
        )
        vehicle = result.scalar_one_or_none()
        
        if vehicle:
            # Get last service date
            last_work_order = await self.db.execute(
                select(WorkOrder)
                .where(WorkOrder.vehicle_id == vehicle.id)
                .order_by(desc(WorkOrder.end_time))
                .limit(1)
            )
            last_wo = last_work_order.scalar_one_or_none()
            if last_wo and last_wo.end_time:
                vehicle._last_service_date = last_wo.end_time
            else:
                vehicle._last_service_date = None
        
        return vehicle
    
    def _is_oil_change_service(self, work_order: WorkOrder) -> bool:
        """Check if work order includes an oil change service"""
        if not work_order.items:
            return False
        
        # Check if any item is an oil change service or product
        oil_keywords = ['aceite', 'oil', 'cambio de aceite', 'oil change']
        for item in work_order.items:
            description_lower = (item.description or "").lower()
            if any(keyword in description_lower for keyword in oil_keywords):
                return True
        return False
    
    def _calculate_mileage_history(self, work_orders: List[WorkOrder]) -> List[dict]:
        """Calculate mileage history with differences"""
        mileage_history = []
        previous_mileage = None
        
        for wo in sorted(work_orders, key=lambda x: x.start_time):
            if wo.mileage_at_service:
                mileage_diff = None
                if previous_mileage is not None:
                    mileage_diff = float(wo.mileage_at_service) - float(previous_mileage)
                
                # Get service description from items
                service_description = None
                if wo.items:
                    descriptions = [item.description for item in wo.items[:3]]  # First 3 items
                    service_description = ", ".join(descriptions)
                
                mileage_history.append({
                    "work_order_id": wo.id,
                    "work_order_number": wo.work_order_number,
                    "service_date": wo.start_time,
                    "mileage": wo.mileage_at_service,
                    "mileage_difference": Decimal(str(mileage_diff)) if mileage_diff is not None else None,
                    "service_description": service_description
                })
                previous_mileage = wo.mileage_at_service
        
        # Reverse to show most recent first
        return list(reversed(mileage_history))
    
    async def _get_or_create_oil_change_reminder(
        self,
        vehicle_id: int,
        company_id: int,
        work_order: WorkOrder,
        mileage_interval: Decimal = Decimal(5000),
        time_interval_months: int = 6
    ) -> Optional[OilChangeReminder]:
        """Get existing reminder or create new one for oil change"""
        if not work_order.mileage_at_service or not work_order.end_time:
            return None
        
        # Check if reminder already exists for this work order
        existing = await self.db.execute(
            select(OilChangeReminder)
            .where(
                OilChangeReminder.work_order_id == work_order.id,
                OilChangeReminder.vehicle_id == vehicle_id
            )
        )
        reminder = existing.scalar_one_or_none()
        
        if reminder:
            return reminder
        
        # Calculate next reminder date (6 months from service)
        reminder_date = work_order.end_time + timedelta(days=time_interval_months * 30)
        
        # Calculate estimated next mileage
        estimated_next_mileage = Decimal(str(work_order.mileage_at_service)) + mileage_interval
        
        # Create new reminder
        reminder = OilChangeReminder(
            company_id=company_id,
            vehicle_id=vehicle_id,
            work_order_id=work_order.id,
            reminder_date=reminder_date,
            mileage_at_service=work_order.mileage_at_service,
            estimated_next_mileage=estimated_next_mileage,
            oil_change_mileage_interval=mileage_interval,
            status=ReminderStatus.PENDING
        )
        
        self.db.add(reminder)
        await self.db.flush()
        
        return reminder
    
    async def get_vehicle_status_history(self, vehicle_id: int, company_id: int) -> Optional[dict]:
        """Get complete vehicle status history with all work orders"""
        # Get vehicle with client
        result = await self.db.execute(
            select(Vehicle)
            .options(selectinload(Vehicle.client))
            .where(Vehicle.id == vehicle_id, Vehicle.company_id == company_id)
        )
        vehicle = result.scalar_one_or_none()
        
        if not vehicle:
            return None
        
        # Get all work orders for this vehicle with items and technician
        work_orders_result = await self.db.execute(
            select(WorkOrder)
            .options(
                selectinload(WorkOrder.technician),
                selectinload(WorkOrder.items).selectinload(WorkOrderItem.product),
                selectinload(WorkOrder.items).selectinload(WorkOrderItem.service),
                selectinload(WorkOrder.items).selectinload(WorkOrderItem.warehouse)
            )
            .where(WorkOrder.vehicle_id == vehicle_id, WorkOrder.company_id == company_id)
            .order_by(desc(WorkOrder.start_time))
        )
        work_orders = work_orders_result.scalars().all()
        
        # Calculate totals
        total_services = len(work_orders)
        total_amount = Decimal(0)
        last_service_date = None
        
        for wo in work_orders:
            total_amount += Decimal(str(wo.total_amount or 0))
            if wo.end_time and (not last_service_date or wo.end_time > last_service_date):
                last_service_date = wo.end_time
        
        # Get current mileage (from last work order if available)
        current_mileage = None
        if work_orders:
            last_wo = work_orders[0]  # Already ordered by start_time desc
            if last_wo.mileage_at_service:
                current_mileage = last_wo.mileage_at_service
        
        # Calculate mileage history
        mileage_history = self._calculate_mileage_history(work_orders)
        
        # Get oil change reminders
        reminders_result = await self.db.execute(
            select(OilChangeReminder)
            .where(
                OilChangeReminder.vehicle_id == vehicle_id,
                OilChangeReminder.company_id == company_id
            )
            .order_by(desc(OilChangeReminder.reminder_date))
        )
        reminders = reminders_result.scalars().all()
        
        # Update reminder statuses based on current date and mileage
        now = datetime.now(timezone.utc)
        for reminder in reminders:
            reminder.update_status(float(current_mileage) if current_mileage else None)
        
        # Auto-create reminders for completed oil changes
        oil_change_work_orders = [wo for wo in work_orders if wo.status.value == "completed" and self._is_oil_change_service(wo)]
        for wo in oil_change_work_orders:
            await self._get_or_create_oil_change_reminder(
                vehicle_id,
                company_id,
                wo
            )
        
        await self.db.commit()
        
        # Refresh reminders after creation
        reminders_result = await self.db.execute(
            select(OilChangeReminder)
            .where(
                OilChangeReminder.vehicle_id == vehicle_id,
                OilChangeReminder.company_id == company_id
            )
            .order_by(desc(OilChangeReminder.reminder_date))
        )
        reminders = reminders_result.scalars().all()
        
        return {
            "vehicle": vehicle,
            "work_orders": work_orders,
            "oil_change_reminders": reminders,
            "mileage_history": mileage_history,
            "total_services": total_services,
            "total_amount": total_amount,
            "last_service_date": last_service_date,
            "current_mileage": current_mileage
        }
