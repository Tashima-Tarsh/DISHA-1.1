
# PlayerPoolEntry


## Properties

Name | Type
------------ | -------------
`id` | string
`name` | string
`team` | string
`role` | string
`credits` | number
`battingStyle` | string
`bowlingStyle` | string
`battingOrderProjected` | number
`expectedOvers` | number
`projectedOwnership` | number
`captainPercentage` | number
`viceCaptainPercentage` | number
`projectedPoints` | number

## Example

```typescript
import type { PlayerPoolEntry } from '@disha/api-client'

// TODO: Update the object below with actual values
const example = {
  "id": null,
  "name": null,
  "team": null,
  "role": null,
  "credits": null,
  "battingStyle": null,
  "bowlingStyle": null,
  "battingOrderProjected": null,
  "expectedOvers": null,
  "projectedOwnership": null,
  "captainPercentage": null,
  "viceCaptainPercentage": null,
  "projectedPoints": null,
} satisfies PlayerPoolEntry

console.log(example)

// Convert the instance to a JSON string
const exampleJSON: string = JSON.stringify(example)
console.log(exampleJSON)

// Parse the JSON string back to an object
const exampleParsed = JSON.parse(exampleJSON) as PlayerPoolEntry
console.log(exampleParsed)
```

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


