import request from './request'

const pathSegment = (value) => encodeURIComponent(value)

export const analyticsApi = {
  profile: (studentId) =>
    request.get(`/analytics/students/${pathSegment(studentId)}/profile`),
  trend: (studentId) =>
    request.get(`/analytics/students/${pathSegment(studentId)}/trend`),
  weaknesses: (studentId) =>
    request.get(`/analytics/students/${pathSegment(studentId)}/weaknesses`),
}
