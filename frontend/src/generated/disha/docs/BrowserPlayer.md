
# BrowserPlayer


## Properties

Name | Type
------------ | -------------
`playerId` | string
`name` | string
`team` | string
`role` | string
`credits` | number
`selectedByPct` | number

## Example

```typescript
import type { BrowserPlayer } from '@disha/api-client'

// TODO: Update the object below with actual values
const example = {
  "playerId": null,
  "name": null,
  "team": null,
  "role": null,
  "credits": null,
  "selectedByPct": null,
} satisfies BrowserPlayer

console.log(example)

// Convert the instance to a JSON string
const exampleJSON: string = JSON.stringify(example)
console.log(exampleJSON)

// Parse the JSON string back to an object
const exampleParsed = JSON.parse(exampleJSON) as BrowserPlayer
console.log(exampleParsed)
```

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


