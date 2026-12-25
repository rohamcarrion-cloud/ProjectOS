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

export type Task = {
  id: number
  title: string
  completed: boolean
  position: number
  tags: Tag[]
  created_at: string
  updated_at: string
}

export type TasksPayload = {
  items: Task[]
}

export type Note = {
  id: number
  title: string
  body: string
  position: number
  tags: Tag[]
  created_at: string
  updated_at: string
}

export type NotesPayload = {
  items: Note[]
}
