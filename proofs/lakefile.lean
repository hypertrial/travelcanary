import Lake
open Lake DSL
package travelcanary
lean_lib TravelCanary
@[default_target]
lean_exe canary where
  root := `Main
