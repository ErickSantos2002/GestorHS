import { Routes, Route, Navigate } from 'react-router-dom'
import { ConsultaPage } from './ConsultaPage'

export default function ConsultaRoutes() {
  return (
    <Routes>
      <Route index element={<ConsultaPage />} />
      <Route path="cnpj/:cnpj" element={<ConsultaPage />} />
      <Route path="serie/:serie" element={<ConsultaPage />} />
      <Route path="*" element={<Navigate to="/consulta" replace />} />
    </Routes>
  )
}
