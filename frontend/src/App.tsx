import { Routes, Route, Navigate } from 'react-router-dom'
import Layout from './components/Layout'
import Dashboard from './pages/Dashboard'
import Prediction from './pages/Prediction'
import Analysis from './pages/Analysis'
import Data from './pages/Data'
import Bracket from './pages/Bracket'
import MatchPrediction from './pages/MatchPrediction'
import Chat from './pages/Chat'
import LiveUpdate from './pages/LiveUpdate'

function App() {
  return (
    <Routes>
      <Route path="/" element={<Layout />}>
        <Route index element={<Navigate to="/dashboard" replace />} />
        <Route path="dashboard" element={<Dashboard />} />
        <Route path="prediction" element={<Prediction />} />
        <Route path="live" element={<LiveUpdate />} />
        <Route path="bracket" element={<Bracket />} />
        <Route path="match" element={<MatchPrediction />} />
        <Route path="chat" element={<Chat />} />
        <Route path="analysis" element={<Analysis />} />
        <Route path="data" element={<Data />} />
      </Route>
    </Routes>
  )
}

export default App
