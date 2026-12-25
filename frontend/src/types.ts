export type Tag = {
  id: number
  name: string
}

export type FocusItem = {
  id: number
  title: string
  focus_date: string
  completed: boolean
  position: number
  tags: Tag[]
  created_at: string
  updated_at: string
}

export type TodayPayload = {
  date: string
  items: FocusItem[]
}
