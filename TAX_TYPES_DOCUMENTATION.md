# Tipos de Impuesto - Documentación

## 📋 Tipos de Impuesto Disponibles

El sistema ahora incluye un campo `tax_type` en los modelos `Product` y `Service` que permite especificar el tipo de impuesto aplicable. Los tipos disponibles son:

### 🏷️ Opciones de TaxType

| Valor | Descripción | Porcentaje |
|-------|-------------|------------|
| `"0"` | **0%** | Sin impuesto |
| `"5"` | **5%** | IVA reducido |
| `"15"` | **15%** | IVA estándar |
| `"no_objeto"` | **No Objeto** | No es objeto de IVA |
| `"exento_iva"` | **Exento IVA** | Exento de IVA |

## 🔧 Implementación Técnica

### Enum TaxType

```python
class TaxType(str, enum.Enum):
    """Tipos de impuestos disponibles"""
    ZERO = "0"                    # 0%
    FIVE = "5"                    # 5%
    NO_OBJECT = "no_objeto"       # No objeto
    EXEMPT = "exento_iva"         # Exento IVA
    FIFTEEN = "15"                # 15%
```

### Modelos Actualizados

#### Product Model
```python
class Product(Base):
    # ... otros campos ...
    tax_type = Column(Enum(TaxType), default=TaxType.FIFTEEN, nullable=False)
```

#### Service Model
```python
class Service(Base):
    # ... otros campos ...
    tax_type = Column(Enum(TaxType), default=TaxType.FIFTEEN, nullable=False)
```

## 📊 Ejemplos de Uso

### Crear Producto con Tipo de Impuesto Específico

```python
# Producto con 0% de IVA (software)
product = Product(
    name="Licencia Software",
    code="SW001",
    unit_price=99.99,
    tax_type=TaxType.ZERO,
    # ... otros campos
)

# Producto con 5% de IVA (accesorios)
product = Product(
    name="Mouse Inalámbrico",
    code="ACC001",
    unit_price=25.99,
    tax_type=TaxType.FIVE,
    # ... otros campos
)

# Producto exento de IVA
product = Product(
    name="Laptop",
    code="HW001",
    unit_price=899.99,
    tax_type=TaxType.EXEMPT,
    # ... otros campos
)
```

### Crear Servicio con Tipo de Impuesto Específico

```python
# Servicio no objeto de IVA (consultoría)
service = Service(
    name="Consultoría IT",
    code="CONS001",
    unit_price=150.00,
    tax_type=TaxType.NO_OBJECT,
    # ... otros campos
)

# Servicio con 0% de IVA (desarrollo)
service = Service(
    name="Desarrollo Web",
    code="DES001",
    unit_price=200.00,
    tax_type=TaxType.ZERO,
    # ... otros campos
)
```

## 🗄️ Base de Datos

### Migración

La migración `002_add_tax_type_field.py` agrega:

1. **Enum TaxType** en la base de datos
2. **Columna tax_type** en las tablas `products` y `services`
3. **Valor por defecto** `"15"` para registros existentes

### Estructura de la Columna

```sql
-- Enum creado
CREATE TYPE taxtype AS ENUM ('0', '5', 'no_objeto', 'exento_iva', '15');

-- Columna agregada
ALTER TABLE products ADD COLUMN tax_type taxtype NOT NULL DEFAULT '15';
ALTER TABLE services ADD COLUMN tax_type taxtype NOT NULL DEFAULT '15';
```

## 🔄 API Endpoints

### Esquemas Pydantic Actualizados

#### ProductCreate/ProductUpdate
```python
class ProductBase(BaseModel):
    # ... otros campos ...
    tax_type: TaxType = TaxType.FIFTEEN

class ProductUpdate(BaseModel):
    # ... otros campos ...
    tax_type: Optional[TaxType] = None
```

#### ServiceCreate/ServiceUpdate
```python
class ServiceBase(BaseModel):
    # ... otros campos ...
    tax_type: TaxType = TaxType.FIFTEEN

class ServiceUpdate(BaseModel):
    # ... otros campos ...
    tax_type: Optional[TaxType] = None
```

### Ejemplo de Request

```json
{
  "name": "Producto Ejemplo",
  "code": "PROD001",
  "unit_price": 100.00,
  "tax_type": "0",
  "category_id": 1,
  "company_id": 1
}
```

## 📈 Casos de Uso Comunes

### 1. Productos con 0% de IVA
- Software y licencias
- Libros y publicaciones
- Productos de primera necesidad

### 2. Productos con 5% de IVA
- Accesorios de computadora
- Algunos productos de consumo

### 3. Productos con 15% de IVA
- La mayoría de productos
- Servicios estándar

### 4. Productos No Objeto de IVA
- Servicios de consultoría
- Servicios profesionales

### 5. Productos Exentos de IVA
- Algunos servicios de salud
- Servicios educativos
- Productos específicos por ley

## 🧪 Testing

### Datos de Prueba

El script `seed_multi_tenant.py` incluye ejemplos de diferentes tipos de impuesto:

- **Software**: `TaxType.ZERO` (0%)
- **Hardware**: `TaxType.EXEMPT` (Exento)
- **Accesorios**: `TaxType.FIVE` (5%)
- **Consultoría**: `TaxType.NO_OBJECT` (No objeto)
- **Desarrollo**: `TaxType.ZERO` (0%)
- **Mantenimiento**: `TaxType.EXEMPT` (Exento)

### Verificar Tipos de Impuesto

```python
# Verificar tipo de impuesto de un producto
product = await product_service.get_product_by_id(db, product_id)
print(f"Tipo de impuesto: {product.tax_type.value}")

# Filtrar productos por tipo de impuesto
products = await product_service.get_products_by_tax_type(db, TaxType.ZERO)
```

## 🔍 Validaciones

### Validaciones Implementadas

1. **Tipo de dato**: Solo acepta valores del enum `TaxType`
2. **Valor por defecto**: `TaxType.FIFTEEN` si no se especifica
3. **Obligatorio**: El campo no puede ser NULL
4. **Validación en API**: Los esquemas Pydantic validan el tipo

### Ejemplo de Validación

```python
# Validación automática en Pydantic
try:
    product_data = ProductCreate(
        name="Producto",
        code="PROD001",
        unit_price=100.00,
        tax_type="invalid_type"  # Esto generará un error
    )
except ValidationError as e:
    print(f"Error de validación: {e}")
```

## 📝 Notas Importantes

1. **Compatibilidad**: Los registros existentes se actualizan automáticamente a `"15"`
2. **Flexibilidad**: Cada producto/servicio puede tener su propio tipo de impuesto
3. **Escalabilidad**: Fácil agregar nuevos tipos de impuesto si es necesario
4. **Auditoría**: El campo se incluye en logs y reportes

## 🚀 Próximos Pasos

Para implementar estos cambios:

1. **Ejecutar migración**:
   ```bash
   alembic upgrade head
   ```

2. **Actualizar datos existentes** (opcional):
   ```sql
   UPDATE products SET tax_type = '15' WHERE tax_type IS NULL;
   UPDATE services SET tax_type = '15' WHERE tax_type IS NULL;
   ```

3. **Probar con datos de ejemplo**:
   ```bash
   python seed_multi_tenant.py
   ```

4. **Verificar en API**:
   - Crear productos/servicios con diferentes tipos de impuesto
   - Verificar que se guardan correctamente
   - Probar filtros por tipo de impuesto
